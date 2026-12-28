"""Measure schema compilation from loaded sources and navigation of a retained schema."""
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
import sys
import tempfile


ROOT = "type Query { user(id: ID!): User }\ntype User { name: String! }"
POSTS = ("extend type User { nickname: String posts(first: Int!): [Post!]! }\n"
         "type Post { title: String! }")
SAMPLE = r"""
namespace graphql.schema

test "preflight borrowed directive locations and defaults" {
    let source = "type Query { id: ID }
        directive @tag(\"ids\" values: [Int!] = [1, 2] n: Int) on FIELD_DEFINITION"
    let file = graphql.SourceInput { name: "schema.graphqls", text: move source }
    let .Ok(sources) = graphql.load_sources([file], graphql.Options {}, 1) else { assert false
        return }
    let .Ok(s) = compile(move sources, CompileOptions {}) else { assert false
        return }
    let .Some(tag) = s.view().directive("tag") else { assert false
        return }
    let .Some(arg) = tag.members().at(0) else { assert false
        return }
    let loc = arg.located()
    let before = std.perf.heap_allocs()
    let first = tag.location_at(0)
    let missing = tag.location_at(1)
    let index = child_index(loc, .DefaultValue)
    assert std.perf.heap_allocs() == before
    assert first is .Some(a) && a.original() == .Some("FIELD_DEFINITION")
    assert missing.is_none()
    assert index is .Some(i) && loc.indexed(i).original() == .Some("[1, 2]")
}

@inline(never)
priv fn navigate(v: SchemaView) -> bool {
    let .Some(q) = v.root("query") else { return false }
    let .Some(user) = v.field(q.name(), "user") else { return false }
    let .Some(ref) = user.type_ref() else { return false }
    let parent = ref.definition()
    let .Some(posts) = v.field(parent.name(), "posts") else { return false }
    let .Some(t) = posts.type_ref() else { return false }
    let .Some(first) = v.argument(parent.name(), posts.name(), "first") else { return false }
    t.definition().name() == "Post" && !t.nullable() && first.required() == .Some(true)
}

priv fn sample(files: Vec<graphql.SourceInput>, count: u64) -> str needs { std.test.Asserts } {
    let rows = ""
    // Loading and schema destruction are outside the timed interval.
    for i in 0..110 {
        let .Ok(sources) = graphql.load_sources(files, graphql.Options {}, 1) else { assert false
            return "" }
        let allocs = std.perf.heap_allocs()
        let bytes = std.perf.heap_bytes()
        let start = std.perf.now_ns()
        let result = compile(move sources, CompileOptions {})
        let elapsed = std.perf.now_ns() - start
        let used = std.perf.heap_allocs() - allocs
        let volume = std.perf.heap_bytes() - bytes
        let .Ok(s) = result else { assert false
            return "" }
        assert s.view().types().len() == count && navigate(s.view())
        if i >= 10 { rows.push("compile $elapsed $used $volume\n") }
    }
    let .Ok(sources) = graphql.load_sources(files, graphql.Options {}, 1) else { assert false
        return "" }
    let .Ok(s) = compile(move sources, CompileOptions {}) else { assert false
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
    root, posts = ROOT, POSTS
    if n:
        root += "\ninterface Node { id: ID! }"
        for i in range(n):
            root += f"\ntype T{i} implements Node {{ id: ID! }}"
            posts += f"\nextend type T{i} {{ next: T{(i + 1) % n} }}"
    count = 3 + n + bool(n)
    expected = count + int("--inject" in sys.argv)
    return f"""
priv fn files_{name}() -> Vec<graphql.SourceInput> {{
    [graphql.SourceInput {{ name: "root.graphqls", text: {json.dumps(root)} }},
     graphql.SourceInput {{ name: "posts.graphqls", text: {json.dumps(posts)} }}]
}}

test "preflight {name}" {{
    let .Ok(sources) = graphql.load_sources(files_{name}(), graphql.Options {{}}, 1) else {{ assert false
        return }}
    let .Ok(s) = compile(move sources, CompileOptions {{}}) else {{ assert false
        return }}
    assert s.view().types().len() == {expected} && navigate(s.view())
    assert s.view().field("User","posts") is .Some(d) && d.located().original() == .Some("posts(first: Int!): [Post!]!")
    assert s.view().field("T127","next").is_some() == {str(bool(n)).lower()}
}}

test "measure {name}" {{
    let rows = sample(files_{name}(), {count})
    provide {{ std.sys.Host }} {{ std.sys.Stdio.write_out(std.bytes.of_str(rows))? }}
}}
"""


def summarize(report):
    assert report["ok"] and report["passed"] == 2
    for case in report["choices"]:
        name = case["name"].split()[-1]
        rows = [line.split() for line in case["observation"]["stdout"].splitlines() if line.strip()]
        for op, samples, size in [("compile", 100, 1), ("lookup", 10, 50000)]:
            data = [list(map(int, row[1:])) for row in rows if row[0] == op]
            assert len(data) == samples and all(len(row) == 3 for row in data)
            ns, allocs, volume = (median(col) / size for col in zip(*data))
            print(f"{name} {op} {ns:.1f} ns {allocs:.0f} allocations {volume:.0f} bytes")
            if op == "lookup":
                assert all(a == b == 0 for _, a, b in data)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        for source in Path.cwd().glob("*.blood"):
            if source.is_file():
                shutil.copy(source, tmp)
        code = SAMPLE + fixture("profile", 0) + fixture("expanded", 128)
        Path(tmp, "schema_bench_tests.blood").write_text(code)
        env = dict(os.environ, BLOOD_NO_VERDICT_CACHE="1")
        cmd = ["blood", "test", "--release"]
        subprocess.run(cmd + ["-k", "preflight"], cwd=tmp, env=env, check=True)
        output = subprocess.check_output(cmd + ["--json", "--show-output", "-k", "measure "],
                                         cwd=tmp, env=env)
        summarize(json.loads(output))


if __name__ == "__main__":
    main()
