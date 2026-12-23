"""Generate isolated Blood benchmarks so bench exports stay out of the library."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

cases = {
    "small": ("parse", "{ viewer { name } }"),
    "complex": ("parse", "query Search($q: String!) { search(q: $q) { ...Hit ... on User { friends { id } } } } fragment Hit on Item { id title }"),
    "large": ("parse", "{ " + " ".join(f"f{i} {{ id name }}" for i in range(256)) + " }"),
    "schema": ("parse", "".join(f"type T{i} {{ id: ID! names: [String!]! }}\n" for i in range(128))),
    "escaped": ("parse", '{ f(x: "' + r'\n\u0041\"😀' * 128 + '") }'),
    "malformed": ("parse", "query Q { viewer { id }"),
    "deep": ("parse", "{ f " * 48 + "}" * 48),
    "value": ("parse_value", "[1, $x, {ok: true}]"),
    "constant": ("parse_value", "{x: [1, null, ENUM]}"),
    "type": ("parse_type", "[[ID!]!]!"),
    "coordinate": ("parse_schema_coordinate", "User.posts(first:)"),
}


def generate(name, op, text, locations):
    label = f"{name}_{'on' if locations else 'off'}_{len(text.encode())}"
    literal = json.dumps(text, ensure_ascii=False).replace("$", "$$")
    suffix = ""
    if op == "parse_value":
        suffix = ", true" if name == "constant" else ", false"
    call = f"{op}_with(input, Options {{ locations: {str(locations).lower()} }}{suffix})"
    expected = "is_err" if name == "malformed" else "is_ok"
    if "--inject" in sys.argv and name == "small":
        expected = "is_err"
    return f"""
test "preflight {label}" {{
    let input = {literal}
    assert {call}.{expected}()
}}

pub fn bench_{label}(mut b: std.perf.Bencher) -> u64 {{
    let input = {literal}
    let count = 0u64
    while b.step() {{
        if {call}.{expected}() {{ count = count.wrapping_add(1u64) }}
    }}
    count
}}
"""


with tempfile.TemporaryDirectory() as tmp:
    for source in Path.cwd().glob("*.blood"):
        if source.is_file():
            shutil.copy(source, tmp)
    code = "".join(generate(name, op, text, loc)
                   for name, (op, text) in cases.items() for loc in (True, False))
    Path(tmp, "workloads.blood").write_text("namespace graphql\n" + code)
    subprocess.run(["blood", "test", "--release", "-k", "preflight"], cwd=tmp, check=True)
    subprocess.run(["blood", "bench", "--samples", "7", "--warmup-ms", "50",
                    "--min-ms", "50"], cwd=tmp, check=True)
