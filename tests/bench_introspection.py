"""Time complete in-memory snapshot imports and borrowed lookup on retained schemas."""
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
import sys
import tempfile


SAMPLE = r"""
namespace graphql.introspection

test "preflight thousand input and default chains" {
    for defaults in [false,true] {
        verify_chain(1000,defaults,false)?
        verify_chain(1000,defaults,true)?
        verify_cycle(1000,defaults)?
    }
}

@inline(never)
priv fn navigate(v: graphql.schema.SchemaView) -> bool {
    let .Some(q) = v.root("query") else { return false }
    let .Some(u) = v.field(q.name(),"user") else { return false }
    let .Some(t) = u.type_ref() else { return false }
    let parent = t.definition().name()
    let .Some(posts) = v.field(parent,"posts") else { return false }
    let .Some(r) = posts.type_ref() else { return false }
    let .Some(arg) = v.argument(parent,posts.name(),"first") else { return false }
    r.definition().name() == "Post" && !r.nullable() && arg.required() == .Some(true)
        && posts.coverage("isDeprecated") == .Some(.Reported)
}

priv fn sample(input: graphql.SourceInput, count: u64) -> str needs { std.test.Asserts } {
    let rows = ""
    let options = Options {}
    for i in 0..110 {
        let allocs = std.perf.heap_allocs()
        let bytes = std.perf.heap_bytes()
        let start = std.perf.now_ns()
        let result = load(input, options)
        let elapsed = std.perf.now_ns() - start
        let used = std.perf.heap_allocs() - allocs
        let volume = std.perf.heap_bytes() - bytes
        let .Ok(s) = result else { assert false
            return "" }
        assert s.view().types().len() == count && navigate(s.view())
        if i >= 10 { rows.push("import $elapsed $used $volume\n") }
    }
    let .Ok(s) = load(input,options) else { assert false
        return "" }
    let v = s.view()
    for i in 0..12 {
        let hits = 0u64
        let allocs = std.perf.heap_allocs()
        let bytes = std.perf.heap_bytes()
        let start = std.perf.now_ns()
        for j in 0..50000 {
            if navigate(v).black_box() { hits += 1 }
        }
        let elapsed = std.perf.now_ns() - start
        let used = std.perf.heap_allocs() - allocs
        let volume = std.perf.heap_bytes() - bytes
        assert hits == 50000
        if i >= 2 { rows.push("lookup $elapsed $used $volume\n") }
    }
    move rows
}
"""


def fixture(name, n):
    def ref(key, kind="SCALAR"):
        return dict(kind=kind, name=key)

    def required(inner):
        return dict(kind="NON_NULL", ofType=inner)

    def field(key, target, arg=None):
        args = [] if not arg else [dict(name=arg[0], type=required(ref(arg[1])),
                                       defaultValue=None, isDeprecated=False)]
        return dict(name=key, type=target, args=args, isDeprecated=False)

    def obj(key, fields, interfaces=()):
        return dict(kind="OBJECT", name=key, fields=fields, interfaces=interfaces)

    posts = required(dict(kind="LIST", ofType=required(ref("Post", "OBJECT"))))
    types = [
        obj("Query", [field("user", ref("User", "OBJECT"), ("id", "ID"))]),
        obj("User", [field("name", required(ref("String"))), field("nickname", ref("String")),
                     field("posts", posts, ("first", "Int"))]),
        obj("Post", [field("title", required(ref("String")))]),
    ]
    if n:
        identifier = field("id", required(ref("ID")))
        types.append(dict(kind="INTERFACE", name="Node", fields=[identifier], interfaces=[],
                          possibleTypes=[ref(f"T{i}", "OBJECT") for i in range(n)]))
        for i in range(n):
            next_field = field("next", ref(f"T{(i + 1) % n}", "OBJECT"))
            types.append(obj(f"T{i}", [identifier, next_field], [ref("Node", "INTERFACE")]))
    data = {"__schema": dict(queryType=dict(name="Query"), mutationType=None, subscriptionType=None,
                             types=types, directives=[])}
    text = json.dumps(data, separators=(",", ":"))
    size = len(text.encode())
    print(f"{name} {size} bytes {len(types)} types", flush=True)
    expected = len(types) + int("--inject" in sys.argv)
    return f"""
priv fn input_{name}() -> graphql.SourceInput {{
    graphql.SourceInput {{ name: "schema.json", text: {json.dumps(text)} }}
}}

test "preflight {name}" {{
    let input = input_{name}()
    assert input.text.len() == {size}
    let .Ok(s) = load(input, Options {{}}) else {{ assert false
        return }}
    assert s.view().types().len() == {expected} && navigate(s.view())
    assert s.view().field("User","posts") is .Some(d) && d.json_path() == .Some("/__schema/types/1/fields/2")
    assert s.view().field("T255","next").is_some() == {str(bool(n)).lower()}
}}

test "measure {name}" {{
    let rows = sample(input_{name}(), {len(types)})
    provide {{ std.sys.Host }} {{ std.sys.Stdio.write_out(std.bytes.of_str(rows))? }}
}}
"""


def main():
    with tempfile.TemporaryDirectory() as tmp:
        for path in Path.cwd().glob("*.blood"):
            if path.is_file():
                shutil.copy(path, tmp)
        for fixture_file in ["import_tests.blood", "import_types_tests.blood", "import_chain_tests.blood"]:
            shutil.copy(Path("tests", fixture_file), tmp)
        code = SAMPLE + fixture("profile", 0) + fixture("expanded", 256)
        Path(tmp, "import_bench_tests.blood").write_text(code)
        env = dict(os.environ, BLOOD_NO_VERDICT_CACHE="1")
        cmd = ["blood", "test", "--release"]
        subprocess.run(cmd + ["-k", "preflight"], cwd=tmp, env=env, check=True)
        output = subprocess.check_output(cmd + ["--json", "--show-output", "-k", "measure "],
                                         cwd=tmp, env=env)
        report = json.loads(output)
        assert report["ok"] and report["passed"] == 2
        for case in report["choices"]:
            name = case["name"].split()[-1]
            rows = [line.split() for line in case["observation"]["stdout"].splitlines() if line.strip()]
            for op, samples, size in [("import", 100, 1), ("lookup", 10, 50000)]:
                data = [list(map(int, row[1:])) for row in rows if row[0] == op]
                assert len(data) == samples and all(len(row) == 3 for row in data)
                ns, allocs, volume = (median(col) / size for col in zip(*data))
                print(f"{name} {op} {ns:.1f} ns {allocs:.0f} allocations {volume:.0f} bytes")
                if op == "lookup":
                    assert all(a == b == 0 for _, a, b in data)


if __name__ == "__main__":
    main()
