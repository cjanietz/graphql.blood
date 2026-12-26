"""Time validation of prebuilt operations. Add --keys for tiny and wide response-key groups."""
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
import sys
import tempfile

PROFILE = ("query Profile($id: ID!, $first: Int!) { user(id: $id) { name label: nickname "
           "posts(first: $first) { title } } }")
SCHEMA = [
    ("root.graphqls", "type Query { user(id: ID!): User } type User { name: String! }"),
    ("posts.graphqls", "extend type User { nickname: String posts(first: Int!): [Post!]! } "
                       "type Post { title: String! }"),
]
IDS = [("root.graphqls", "type Query { id: ID }")]
DIAMONDS = "query Deep { ...F0 } " + "".join(
    f"fragment F{i} on Query {{ ...L{i} ...R{i} }} "
    f"fragment L{i} on Query {{ ...F{i+1} }} fragment R{i} on Query {{ ...F{i+1} }} "
    for i in range(64)) + "fragment F64 on Query { id }"
FIXTURES = {
    "profile": (SCHEMA, PROFILE, ""),
    "missing": (SCHEMA, "query Profile($id: ID!) { user(id: $id) { posts { title } } }", "MISSING_ARGUMENT"),
    "diamonds": (IDS, DIAMONDS, ""),
    "aliases": (IDS, "{ " + "k:id " * 64 + "}", ""),
}
LIMITS = (50000, 5000)
if "--keys" in sys.argv:
    # 1,024 aliased fields cost 3,074 syntax units and at most 523,776 pairs.
    LIMITS = (526850, 523776)
    for size in (2, 1024):
        FIXTURES[f"repeated{size}"] = (IDS, "{ " + "k:id " * size + "}", "")
        FIXTURES[f"distinct{size}"] = (IDS, "{ " + " ".join(f"k{i}:id" for i in range(size)) + " }", "")
    with_arg = [("root.graphqls", "type Query { id(n: Int): ID }")]
    for size in (2, 64, 256):
        FIXTURES[f"argument{size}"] = (with_arg, "{ " + "k:id(n:1) " * size + "}", "")
    FIXTURES["variable256"] = (with_arg, "query Q($x: Int) { " + "k:id(n:$x) " * 256 + "}", "")
    FIXTURES["distinctArg256"] = (with_arg, "{ " + " ".join(f"k{i}:id(n:1)" for i in range(256)) + " }", "")

HARNESS = r"""
namespace graphql.validate

test "preflight deep comparisons" {
    compare_chain(1000, "id", 26026, 1001, "")?
    compare_chain(1000, "id", 26025, 1001, "VALIDATION_LIMIT")?
    compare_chain(1000, "id", 26026, 1000, "VALIDATION_LIMIT")?
    compare_chain(1000, "id:name", 26027, 1001, "FIELD_CONFLICT")?
}

priv fn sample(s: view graphql.schema.Schema, move input: Input, label: str, error: str,
               timed: bool, mut rows: str) needs { std.test.Asserts } {
    let count = if timed { 110u64 } else { 1u64 }
    let opts = Options { max_work: %d, max_spreads: 1000, max_field_pairs: %d, max_issues: 10 }
    for i in 0..count {
        let allocs = std.perf.heap_allocs()
        let bytes = std.perf.heap_bytes()
        let start = std.perf.now_ns()
        let result = document(s.view(), input, opts)
        let elapsed = std.perf.now_ns() - start
        let used = std.perf.heap_allocs() - allocs
        let volume = std.perf.heap_bytes() - bytes
        match result {
            .Ok(d) => { assert error.is_empty() && d.operation_count() == 1 }
            .Err(r) => {
                assert !error.is_empty() && r.issues().len() == 1 && r.issues()[0].code == error
                assert r.related_excerpt(0, 0) == .Some("first: Int!")
                if label == "indexed" { assert r.excerpt(0) == .Some("posts { title }") }
                else { assert r.excerpt(0).is_none() }
            }
        }
        if i >= 10 { rows.push("$label $elapsed $used $volume\n") }
    }
}

priv fn fixture(sdl: Vec<graphql.SourceInput>, query: str, error: str, timed: bool) -> str needs { std.test.Asserts } {
    let .Ok(files) = graphql.load_sources(sdl, graphql.Options {}, 1) else { assert false
        return "" }
    let .Ok(schema) = graphql.schema.compile(move files, graphql.schema.CompileOptions {}) else { assert false
        return "" }
    let source = graphql.SourceInput { name: "query.graphql", text: query.clone() }
    let .Ok(ops) = graphql.load_sources([move source], graphql.Options {}, 1) else { assert false
        return "" }
    let .Ok(index) = graphql.index_documents(move ops, 1000, 1) else { assert false
        return "" }
    let .Ok(tree) = graphql.parse_with(query, graphql.Options { locations: false }) else { assert false
        return "" }
    let rows = ""
    sample(schema, .Indexed(index), "indexed", error, timed, mut rows)
    sample(schema, .Detached(tree.root), "detached", error, timed, mut rows)
    move rows
}
""" % LIMITS


def quote(text):
    return json.dumps(text).replace("$", "$$")


def generate(name, schema, query, code):
    files = ", ".join(f"graphql.SourceInput {{ name: {quote(path)}, text: {quote(text)} }}"
                      for path, text in schema)
    args = f"[{files}], {quote(query)}, {quote(code)}"
    if "--inject" in sys.argv and name == "profile":
        code = "MISSING_ARGUMENT"
    return f"""
test "preflight {name}" {{
    let rows = fixture([{files}], {quote(query)}, {quote(code)}, false)
    assert rows.is_empty()
}}

test "measure {name}" {{
    let rows = fixture({args}, true)
    provide {{ std.sys.Host }} {{ std.sys.Stdio.write_out(std.bytes.of_str(rows))? }}
}}
"""


def run_benchmarks(code, count, extra_sources=()):
    with tempfile.TemporaryDirectory() as tmp:
        for path in Path.cwd().glob("*.blood"):
            if path.is_file():
                shutil.copy(path, tmp)
        for path in extra_sources:
            shutil.copy(path, tmp)
        Path(tmp, "operation_bench_tests.blood").write_text(code)
        env = dict(os.environ, BLOOD_NO_VERDICT_CACHE="1")
        cmd = ["blood", "test", "--release"]
        subprocess.run(cmd + ["-k", "preflight"], cwd=tmp, env=env, check=True)
        output = subprocess.check_output(cmd + ["--json", "--show-output", "-k", "measure "],
                                         cwd=tmp, env=env)
        report = json.loads(output)
        assert report["ok"] and report["passed"] == count
        for case in report["choices"]:
            name = case["name"].split()[-1]
            rows = [line.split() for line in case["observation"]["stdout"].splitlines() if line.strip()]
            for kind in ("indexed", "detached"):
                data = [list(map(int, row[1:])) for row in rows if row[0] == kind]
                assert len(data) == 100 and all(len(row) == 3 for row in data)
                ns, allocs, volume = map(median, zip(*data))
                print(f"{name} {kind} {ns:.1f} ns {allocs:.0f} allocations {volume:.0f} bytes")


if __name__ == "__main__":
    code = HARNESS + "".join(generate(name, *values) for name, values in FIXTURES.items())
    run_benchmarks(code, len(FIXTURES), ["tests/validation_deep_tests.blood"])
