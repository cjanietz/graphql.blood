"""Measure field positions on a retained document and with loading and disposal.

Run from the root with --base <revision> --runs 6 for alternating comparisons.
Each result is the median of process medians, with 3 warmups and 11 samples.
load+N includes loading, walking to N evenly spaced fields and dropping the set.
positions walks all fields on a retained document. Input construction is untimed.
"""
import argparse
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import tempfile

from bench_consumer import baseline


SAMPLE = r"""
namespace graphql

@inline(never)
priv fn positions(sources: SourceSet, n: u64, step: u64) -> u64 {
    let .Some(doc) = sources.at(0) else { return 0 }
    let .Some(op) = doc.root().at(0) else { return 0 }
    let .Some(set) = op.child(.SelectionSet) else { return 0 }
    if set.syntax().children.len() != n { return 0 }
    let sum = n
    if step == 0 { return sum }
    let i = step
    while i <= n {
        let .Some(child) = set.at(i - 1) else { return 0 }
        let .Some(p) = child.position() else { return 0 }
        sum += p.offset + p.line * 3 + p.column * 7
        i += step
    }
    sum
}

@inline(never)
priv fn pipeline(inputs: Vec<SourceInput>, n: u64, step: u64) -> u64 {
    let .Ok(sources) = load_sources(inputs, Options {}, 1) else { return 0 }
    positions(sources, n, step)
}

priv fn sample(mut rows: str, op: str, expected: u64, batch: u64,
               run: || -> u64) needs { std.test.Asserts } {
    for i in 0..14 {
        let hits = 0u64
        let allocs = std.perf.heap_allocs()
        let bytes = std.perf.heap_bytes()
        let start = std.perf.now_ns()
        for j in 0..batch {
            if run().black_box() == expected { hits += 1 }
        }
        let elapsed = std.perf.now_ns() - start
        let used = std.perf.heap_allocs() - allocs
        let volume = std.perf.heap_bytes() - bytes
        assert hits == batch
        if i >= 3 { rows.push("$op $batch $elapsed $used $volume\n") }
    }
}
"""


def fixture(layout, n, inject):
    text = "{"
    if layout == "comment":
        text += " # " + "x" * 65536
    elif layout == "multibyte":
        text += " # " + "🚀" * 16384
    elif layout == "emptylines":
        text += "\r\n" * 32768
    offset, line, column = len(text.encode()), text.count("\n") + 1, 2
    checks = []
    for i in range(n):
        sep = "\n  "
        if layout == "flat":
            sep = " "
        elif layout == "mixed":
            sep = (" # 🚀\r\n  ", "\r\t", "\n \ufeff ")[i % 3]
        field = f"field{i}"
        text += sep + field
        offset += len(sep.encode())
        if layout == "flat":
            column += 1
        else:
            line += 1
            column = 1 + len(sep.replace("\r", "\n").split("\n")[-1])
        checks.append(offset + line * 3 + column * 7)
        offset += len(field)
        column += len(field)
    text += " }"
    label = f"{layout}_{n}_{len(text.encode())}"
    batch = 128 if n < 64 and len(text) < 512 else 8
    calls = []
    for count in sorted({0, 1, min(n, 16), n}):
        step = n // count if count else 0
        expected = n + (sum(checks[step - 1::step]) if step else 0)
        size = batch if count <= 16 else 1
        calls.append(f'    sample(mut rows, "load+{count}", {expected}, {size}, '
                     f'|| {{ pipeline(inputs, {n}, {step}) }})')
    measurements = "\n".join(calls)
    return f"""
test "measure {label}" {{
    let text = ""
    text.push({json.dumps(text, ensure_ascii=False)})
    let inputs: Vec<SourceInput> = [SourceInput {{ name: "doc.graphql", text: move text }}]
    let rows = ""
{measurements}
    let .Ok(sources) = load_sources(inputs, Options {{}}, 1) else {{ assert false
        return }}
    sample(mut rows, "positions", {n + sum(checks) + int(inject)}, {batch if n <= 16 else 1},
           || {{ positions(sources, {n}, 1) }})
    provide {{ std.sys.Host }} {{ std.sys.Stdio.write_out(std.bytes.of_str(rows))? }}
}}
"""


def measure(root, count):
    cmd = ["blood", "test", "--release", "--json", "--show-output", "-k", "measure "]
    run = subprocess.run(cmd, cwd=root, env=dict(os.environ, BLOOD_NO_VERDICT_CACHE="1"),
                         stdout=subprocess.PIPE, text=True)
    if run.returncode:
        raise SystemExit(run.stdout)
    report = json.loads(run.stdout)
    assert report["ok"] and report["passed"] == count
    for case in report["choices"]:
        name = case["name"].split()[-1]
        rows = [line.split() for line in case["observation"]["stdout"].splitlines()
                if line.strip() not in ("", "()")]
        n = int(name.split("_")[1])
        ops = {"load+0", "load+1", f"load+{min(n, 16)}", f"load+{n}", "positions"}
        assert {row[0] for row in rows} == ops
        for op in ops:
            samples = [list(map(int, row[1:])) for row in rows if row[0] == op]
            assert len(samples) == 11 and all(len(row) == 4 for row in samples)
            batch, ns, allocs, volume = map(median, zip(*samples))
            yield (name, op), (ns / batch, allocs / batch, volume / batch)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", help="also measure this local git revision, alternating order")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--inject", action="store_true", help="deliberately fail the checksum")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    cases = [("lines", n) for n in (8, 64, 256, 1024, 4096)]
    cases += [("flat", 4096), ("mixed", 4096), ("comment", 1), ("comment", 64), ("emptylines", 1)]
    cases += [("emptylines", 512), ("multibyte", 512)]
    code = SAMPLE + "".join(fixture(layout, n, args.inject) for layout, n in cases)
    trees = {"current": {p.name: p.read_bytes() for p in Path.cwd().glob("*.blood") if p.is_file()}}
    if args.base:
        trees["base"] = baseline(args.base)
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name, sources in trees.items():
            root = Path(tmp, name)
            root.mkdir()
            for filename, data in sources.items():
                (root / filename).write_bytes(data)
            (root / "position_bench_tests.blood").write_text(code)
        for run in range(args.runs):
            for name in (list(trees) if run % 2 else list(reversed(trees))):
                for key, sample in measure(Path(tmp, name), len(cases)):
                    results.setdefault((*key, name), []).append(sample)
    for (case, op, name), samples in sorted(results.items()):
        ns, allocs, volume = map(median, zip(*samples))
        print(f"{case:20} {op:10} {name:7} {ns:.1f} ns {allocs:.0f} allocations {volume:.0f} bytes")


if __name__ == "__main__":
    main()
