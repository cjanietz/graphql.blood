"""Compare clean parser-only release builds against a local Git revision."""
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter


MAIN = '''namespace client

pub fn main() -> u8 {
    let .Ok(tree) = graphql.parse("{ viewer { name } }") else { return 1 }
    if tree.root.kind == graphql.Kind.Document && tree.root.children[0].kind == graphql.Kind.OperationDefinition { 0 } else { 1 }
}
'''


def baseline(revision):
    commit = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", revision + "^{commit}"],
        text=True,
    ).strip()
    names = subprocess.check_output(
        ["git", "ls-tree", "--name-only", commit], text=True,
    ).splitlines()
    return {name: subprocess.check_output(["git", "show", f"{commit}:{name}"])
            for name in names if name.endswith(".blood")}


def measure(sources):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "graphql").mkdir()
        (root / "client").mkdir()
        for name, data in sources.items():
            (root / "graphql" / name).write_bytes(data)
        (root / "workspace.blood").write_text('Workspace { members: ["client", "graphql"] }\n')
        (root / "client/package.blood").write_text(
            'Package { name: "client", deps: [Dep { name: "graphql", caps: [] }] }\n')
        (root / "client/main.blood").write_text(MAIN)
        start = perf_counter()
        subprocess.run(["blood", "build", "client.main", "--release", "-o", "query"],
                       cwd=root, check=True, stdout=subprocess.DEVNULL)
        elapsed = perf_counter() - start
        subprocess.run([root / "query"], cwd=root, check=True)
        return elapsed, (root / "query").stat().st_size


def main():
    if len(sys.argv) != 2:
        sys.exit("Run from the root with a local baseline revision as the only argument")
    trees = {
        "base": baseline(sys.argv[1]),
        "current": {p.name: p.read_bytes() for p in Path.cwd().glob("*.blood") if p.is_file()},
    }
    results = {name: [] for name in trees}
    for pair in range(10):
        for name in (list(trees) if pair % 2 == 0 else list(reversed(trees))):
            seconds, size = measure(trees[name])
            results[name].append((seconds, size))
            print(f"{pair + 1:2} {name:7} {seconds:.4f} s {size} bytes", flush=True)
    for name, samples in results.items():
        seconds, sizes = zip(*samples)
        print(f"median {name:7} {median(seconds):.4f} s {median(sizes):g} bytes")


if __name__ == "__main__":
    main()
