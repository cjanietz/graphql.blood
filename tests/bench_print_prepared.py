"""Compare public detached and prepared printing from a separate Blood package."""
from collections import defaultdict
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
import tempfile


CLIENT = r'''
namespace client

priv fn name(move text: str) -> graphql.Node {
    graphql.Node { kind: .Name, role: .Name, value: move text }
}

priv fn field(move text: str) -> graphql.Node {
    graphql.Node { kind: .Field, role: .Selections, children: [name(move text)] }
}

priv fn batch(n: u64, count: u64, shared: bool, mut rows: str) needs { std.test.Asserts } {
    let root = graphql.Node { kind: .Document }
    let names: Vec<str> = []
    let expected: Vec<str> = []
    for i in 0..n {
        let key = "Profile$i"
        let sub = graphql.Node { kind: .SelectionSet, role: .SelectionSet, children: [field("id"), field("handle")] }
        if shared {
            sub.children.push(graphql.Node { kind: .FragmentSpread, role: .Selections, children: [name("Details")] })
        }
        let user = field("user")
        user.children.push(move sub)
        let set = graphql.Node { kind: .SelectionSet, role: .SelectionSet, children: [move user] }
        root.children.push(graphql.Node { kind: .OperationDefinition, role: .Definitions, value: "query",
                                          children: [name(key.clone()), move set] })
        if i >= n - count {
            if shared { expected.push("query $key { user { id handle ...Details } } fragment Details on User { avatar displayName }") }
            else { expected.push("query $key { user { id handle } }") }
            names.push(move key)
        }
    }
    if shared {
        let on_user = graphql.Node { kind: .NamedType, role: .TypeCondition, children: [name("User")] }
        let set = graphql.Node { kind: .SelectionSet, role: .SelectionSet, children: [field("avatar"), field("displayName")] }
        root.children.push(graphql.Node { kind: .FragmentDefinition, role: .Definitions,
                                          children: [name("Details"), move on_user, move set] })
    }
    let opts = graphql.print.Options { max_bytes: expected[count - 1].len(), max_depth: 2,
                                       max_spreads: if shared { n } else { 0u64 }, max_issues: 1 }
    let rounds = std.num.max(1u64, 128u64 / n)
    let shape = if shared { "shared" } else { "plain" }
    // Alternate order. Each pass includes preparation, every print and full byte comparisons.
    for sample in 0..13 {
        for side in 0..2 {
            let reuse = (sample + side) % 2 == 0
            let matched = 0u64
            let bytes = std.perf.heap_bytes()
            let allocs = std.perf.heap_allocs()
            let start = std.perf.now_ns()
            for pass in 0..rounds {
                if reuse {
                    let .Ok(doc) = graphql.print.prepare_detached(root, opts) else { assert false
                        return }
                    for j in 0..count {
                        let result = doc.operation(.Named(names[j]))
                        if result is .Ok(s) && s == expected[j] { matched += 1 }
                    }
                } else {
                    for j in 0..count {
                        let result = graphql.print.operation(.Detached(root), .Named(names[j]), opts)
                        if result is .Ok(s) && s == expected[j] { matched += 1 }
                    }
                }
            }
            let ns = std.perf.now_ns() - start
            let used = std.perf.heap_allocs() - allocs
            let volume = std.perf.heap_bytes() - bytes
            assert matched == rounds * count
            if sample >= 2 {
                let path = if reuse { "prepared" } else { "detached" }
                rows.push("$shape $n $count $path $ns $used $volume $rounds\n")
            }
        }
    }
}

test "print batches" {
    let rows = ""
    for shared in [false, true] {
        batch(1, 1, shared, mut rows)
        batch(32, 32, shared, mut rows)
        batch(512, 1, shared, mut rows)
        batch(512, 512, shared, mut rows)
    }
    provide { std.sys.Host } { std.sys.Stdio.write_out(std.bytes.of_str(rows))? }
}
'''


def run(root):
    output = subprocess.check_output(
        ["blood", "test", "--release", "--engine", "native", "-k", "print batches", "--json", "--show-output"],
        cwd=root, env=dict(os.environ, BLOOD_NO_VERDICT_CACHE="1", BLOOD_TEST_TIMEOUT_MS="60000"))
    report = json.loads(output)
    assert report["ok"] and report["passed"] == 1
    samples = defaultdict(list)
    for row in report["choices"][0]["observation"]["stdout"].splitlines():
        if row.startswith(("plain ", "shared ")):
            shape, n, count, path, ns, allocs, volume, rounds = row.split()
            samples[shape, n, count, path].append(tuple(int(v) / int(rounds) for v in (ns, allocs, volume)))
    assert len(samples) == 16 and all(len(data) == 11 for data in samples.values())
    return {key: tuple(map(median, zip(*data))) for key, data in samples.items()}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "graphql").mkdir()
        (root / "client").mkdir()
        for source in Path(__file__).resolve().parents[1].glob("*.blood"):
            if source.is_file():
                shutil.copy(source, root / "graphql")
        (root / "workspace.blood").write_text('Workspace { members: ["client", "graphql"] }\n')
        (root / "client/package.blood").write_text(
            'Package { name: "client", deps: [Dep { name: "graphql", caps: [] }] }\n')
        (root / "client/print_tests.blood").write_text(CLIENT)
        runs = [run(root) for _ in range(3)]
        print("shape operations selected path ns allocations bytes")
        for key in runs[0]:
            ns, allocs, volume = map(median, zip(*(data[key] for data in runs)))
            print(*key, f"{ns:.1f} {allocs:g} {volume:.0f}")
