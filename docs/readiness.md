# Local candidate checklist

Record the tree ID and package version in a report outside the candidate.
Use one line per check in the form `name=pass` or `name=blocked`.
Only record pass when the supporting evidence matches this snapshot.

- **license** — owner approved the project terms and holder, and LICENSE matches.
- **notices** — check fixture provenance and tests/upstream/LICENSE.
- **contact** — confirm a private reporting route without sending a report.
- **audit** — review the candidate diff and paths for credentials, machine paths,
  generated outputs and local workspace files. Check ignore rules separately.
- **clean** — export the candidate tree into a new directory without caches.
  Run all [contributor checks](../CONTRIBUTING.md) and record results.
- **runtime** — confirm matching [runtime evidence](conformance.md) and
  [benchmark results](performance.md). Repeat stale or missing checks.
- **notes** — match the draft notes and changelog to the manifest and record
  compatibility limits, including unavailable coverage metrics.

Run `python3 tests/readiness.py build/readiness.txt` from the checkout.
Any absent, duplicate or unsuccessful check blocks local readiness.
The script evaluates recorded decisions. It cannot grant approval or verify
the supporting evidence. Recheck after changes. Leave tags and remotes alone.
