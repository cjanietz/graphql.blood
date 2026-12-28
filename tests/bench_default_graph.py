"""Compare release schema compilation against a Git revision, excluding loading and teardown.

From the repository root: python3 -B tests/bench_default_graph.py --base f5f2c9b --rounds 5
"""
import argparse
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
import tempfile

from bench_consumer import baseline


SAMPLE = r"""
namespace graphql.schema

priv fn sample(files: Vec<graphql.SourceInput>, n: u64, work: u64, excerpt: str)
        -> str needs { std.test.Asserts } {
    let .Ok(input) = graphql.load_sources(files, graphql.Options {}, 1) else { assert false
        return "" }
    let .Err(short) = compile(move input, CompileOptions { max_work: work - 1 }) else { assert false
        return "" }
    assert short.issues().len() == 1 && short.issues()[0].code == "SCHEMA_LIMIT"
    assert short.excerpt(0) == .Some(excerpt.clone())
    let rows = ""
    for i in 0..16 {
        let .Ok(sources) = graphql.load_sources(files, graphql.Options {}, 1) else { assert false
            return "" }
        let allocs = std.perf.heap_allocs()
        let bytes = std.perf.heap_bytes()
        let start = std.perf.now_ns()
        let result = compile(move sources, CompileOptions { max_work: work })
        let elapsed = std.perf.now_ns() - start
        let used = std.perf.heap_allocs() - allocs
        let volume = std.perf.heap_bytes() - bytes
        let .Ok(s) = result else { assert false
            return "" }
        assert s.view().definition("X") is .Some(x) && x.members().len() == n
        assert s.view().definition("Y") is .Some(y) && y.members().len() == n
        if i >= 3 { rows.push("$elapsed $used $volume\n") }
    }
    move rows
}
"""


def fixture(kind, n):
    # Each {} examines n fields, plus one unit for each activated default.
    field, value, extra = "Int = 0", "{}", ""
    work = 10 + 10 * n + 2 * n * n
    if kind == "omitted":
        field, work = "Int", 10 + 9 * n + n * n
    elif kind == "nulls":
        value, work = "null", 10 + 10 * n
    elif kind == "objects":
        # All edges still target input objects. Each Z literal checks its one field.
        field, extra = "Z = {}", "input Z { x: Int }"
        work += 6 + n
    left = " ".join(f"a{i}: {field}" for i in range(n))
    right = " ".join(f"b{i}: X = {value}" for i in range(n))
    sdl = f"type Query {{ id: ID }}\ninput X {{ {left} }}\ninput Y {{ {right} }}\n{extra}"
    return f"""
test "measure {kind}_{n}" {{
    let file = graphql.SourceInput {{ name: "schema.graphqls", text: {json.dumps(sdl)} }}
    let rows = sample([move file], {n}, {work}, "{value}")
    provide {{ std.sys.Host }} {{ std.sys.Stdio.write_out(std.bytes.of_str(rows))? }}
}}
"""


def measure(path):
    env = dict(os.environ, BLOOD_NO_VERDICT_CACHE="1", BLOOD_TEST_TIMEOUT_MS="60000")
    cmd = ["blood", "test", "--release", "--engine", "native", "--json", "--show-output", "-k", "measure "]
    result = subprocess.run(cmd, cwd=path, env=env, stdout=subprocess.PIPE)
    report = json.loads(result.stdout)
    if result.returncode or not report["ok"]:
        raise SystemExit(result.stdout.decode()[:4000])
    for case in report["choices"]:
        lines = case["observation"]["stdout"].splitlines()
        rows = [list(map(int, line.split())) for line in lines if line.strip() not in ("", "()")]
        assert len(rows) == 13 and all(len(row) == 3 and row[0] > 0 for row in rows)
        yield case["name"].split()[-1], tuple(map(median, zip(*rows)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="f5f2c9b")
    parser.add_argument("--rounds", type=int, default=5, choices=range(1, 21))
    args = parser.parse_args()
    cases = [(kind, n) for kind in ("defaults", "omitted", "nulls", "objects") for n in (4, 32, 256, 960)]
    code = SAMPLE + "".join(fixture(kind, n) for kind, n in cases)
    with tempfile.TemporaryDirectory() as old, tempfile.TemporaryDirectory() as new:
        for name, data in baseline(args.base).items():
            Path(old, name).write_bytes(data)
        for source in Path.cwd().glob("*.blood"):
            if source.is_file():
                shutil.copyfile(source, Path(new, source.name))
        for path in (old, new):
            Path(path, "default_bench_tests.blood").write_text(code)
        results = {}
        for i in range(args.rounds):
            for path in ((old, new) if i % 2 == 0 else (new, old)):
                for name, row in measure(path):
                    results.setdefault((name, path), []).append(row)
        print(f"Median of {args.rounds} rounds of 13 samples, {args.base} -> working tree")
        print("case                 ns                   allocations       allocated bytes")
        for kind, n in cases:
            name = f"{kind}_{n}"
            rows = [results[name, path] for path in (old, new)]
            assert all(len(group) == args.rounds for group in rows)
            a, b = [list(map(median, zip(*group))) for group in rows]
            print(f"{name:15} {a[0]:9.0f} -> {b[0]:8.0f}  {a[1]:6.0f} -> {b[1]:5.0f}  {a[2]:10.0f} -> {b[2]:9.0f}")


if __name__ == "__main__":
    main()
