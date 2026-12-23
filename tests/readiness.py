"""Evaluate the local checklist in docs/readiness.md."""
from pathlib import Path
import sys

required = "license notices contact audit clean runtime notes".split()
lines = Path(sys.argv[1]).read_text().splitlines()
blocked = []
for name in required:
    entries = [line for line in lines if line.startswith(name + "=")]
    if entries != [name + "=pass"]:
        blocked.append(name)
if blocked:
    sys.exit("Blocked: " + ", ".join(blocked))
print("Locally ready")
