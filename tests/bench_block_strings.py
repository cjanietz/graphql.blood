"""Compare release parser time and heap traffic against a local Git revision.

Set BLOCK_LINES to scale the indented LF, CR and CRLF cases.
"""
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile

from bench_consumer import baseline

LINES = int(os.environ.get("BLOCK_LINES", "4096"))
if LINES < 1:
    sys.exit("BLOCK_LINES must be positive")

CASES = {
    "tiny": ("x", "x"),
    "short": ("\r\n  ab" * 4, "ab\nab\nab\nab"),
    "flat": ("abcdef" * 4096, "abcdef" * 4096),
    "escaped": (r'\"""xy' * 4096, '"""xy' * 4096),
    "lf": ("\n  abc" * LINES, "\n".join(["abc"] * LINES)),
    "cr": ("\r  abc" * LINES, "\n".join(["abc"] * LINES)),
    "crlf": ("\r\n  ab" * LINES, "\n".join(["ab"] * LINES)),
    "mixed": ("\n  café\r\t 😀\r\n   \t\r\n\t abc" * 1024, "\n".join(["café\n😀\n \t\nabc"] * 1024)),
    "wide_mixed": ("\r\n  " + "x" * 24568 + "\r  y", "x" * 24568 + "\ny"),
    "blank_lf": ("\n" * 24576, ""),
    "blank_crlf": ("\r\n" * 12288, ""),
    "literal_blank_lf": ("\n" * 24576, ""),
}
SDL = "type Query {\n" + "".join(
    f'  """\r\n  Find a product by ID.\r\n  Returns null if unavailable.\r\n  """\n  product{i}(id: ID!): Product\n'
    for i in range(32)
) + "}\ntype Product { id: ID! }"

HARNESS = r'''
namespace graphql

@inline(never)
priv fn parse_one(text: str, document: bool) -> u64 {
    let result = if document { parse(text) } else { parse_value(text) }
    match result {
        .Ok(t) => t.token_count + t.root.value.len(),
        .Err(_) => 0
    }
}

priv fn sample(text: str, expected: str, document: bool) -> str needs { std.test.Asserts } {
    let result = if document { parse(text) } else { parse_value(text) }
    let .Ok(t) = result else { assert false
        return "" }
    if document {
        assert t.root.kind == .Document && t.root.children[0].children.len() == 33
        for i in 1..33 { assert t.root.children[0].children[i].children[0].value == expected }
    } else { assert t.root.kind == .StringValue && t.root.block && t.root.value == expected }
    let batch = if text.len() < 128 { 512u64 } else { 1u64 }
    let rows = ""
    for i in 0..36 {
        let total = 0u64
        let calls = std.perf.heap_allocs()
        let bytes = std.perf.heap_bytes()
        let start = std.perf.now_ns()
        for j in 0..batch { total += parse_one(text, document).black_box() }
        let ns = std.perf.now_ns() - start
        let used = std.perf.heap_allocs() - calls
        let volume = std.perf.heap_bytes() - bytes
        assert total == batch * (t.token_count + t.root.value.len())
        if i >= 5 { rows.push("$batch $ns $used $volume\n") }
    }
    move rows
}
'''


def fixture(name, text, expected):
    size = len(text.encode())
    seed = json.dumps(text, ensure_ascii=False).replace("$", "$$")
    value = json.dumps(expected, ensure_ascii=False).replace("$", "$$")
    build = 'let text = seed' if name.startswith("literal_") else 'let text = ""\n    text.push(seed)'
    return f'''
test "measure {name}_{size}" {{
    let seed = {seed}
    {build}
    let rows = sample(text, {value}, {str(name == "sdl").lower()})
    provide {{ std.sys.Host }} {{ std.sys.Stdio.write_out(std.bytes.of_str(rows))? }}
}}
'''


def main():
    if len(sys.argv) != 2:
        sys.exit("Run from the root with a local baseline revision as the only argument")
    cases = {name: ('"""' + body + '"""', expected) for name, (body, expected) in CASES.items()}
    cases["sdl"] = SDL, "Find a product by ID.\nReturns null if unavailable."
    code = HARNESS + "".join(fixture(name, *args) for name, args in cases.items())
    trees = {
        "base": baseline(sys.argv[1]),
        "current": {p.name: p.read_bytes() for p in Path.cwd().glob("*.blood") if p.is_file()},
    }
    env = dict(os.environ, BLOOD_NO_VERDICT_CACHE="1")
    samples = {}
    with tempfile.TemporaryDirectory() as tmp:
        for version, files in trees.items():
            root = Path(tmp, version)
            root.mkdir()
            for name, data in files.items():
                (root / name).write_bytes(data)
            (root / "block_bench_tests.blood").write_text(code)
        cmd = ["blood", "test", "--release", "--json", "--show-output", "-k", "measure "]
        for rep in range(5):
            for version in (reversed(trees) if rep % 2 else trees):
                run = subprocess.run(cmd, cwd=Path(tmp, version), env=env, stdout=subprocess.PIPE, text=True)
                if run.returncode:
                    sys.exit(run.stdout)
                report = json.loads(run.stdout)
                assert report["ok"] and report["passed"] == len(cases)
                for case in report["choices"]:
                    name = case["name"].split()[-1]
                    rows = [list(map(int, row.split())) for row in case["observation"]["stdout"].splitlines()
                            if row.strip() not in ("", "()")]
                    assert not case["cached"] and len(rows) == 31
                    batch, ns, allocs, volume = map(median, zip(*rows))
                    samples.setdefault((name, version), []).append((ns / batch, allocs / batch, volume / batch))
    for (name, version), runs in sorted(samples.items()):
        ns, allocations, volume = map(median, zip(*runs))
        print(f"{name:25} {version:7} {ns:9.1f} ns {allocations:5.0f} allocations {volume:8.0f} bytes")


if __name__ == "__main__":
    main()
