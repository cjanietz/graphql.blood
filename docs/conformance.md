# Runtime verification

The phase 5 checks used the parser at 2458291c27ce8f0231e409626b577b4f6ab4046c
with the local test additions, Blood 0.0.20 (#9858feae), Node 22.24.0 and
the GraphQL.js revision in [REVISION](../tests/upstream/REVISION).
Reproduce the upstream setup and failure replay with the
[reference guide](../tests/upstream/README.md).

## Inventory review

Both debug and release checks accounted for 458 records across 189 upstream
tests. All 392 applicable records passed. All 111 named grammar productions
have passing examples and all 21 schema families have tree and rejection
checks. The [manifest](../tests/upstream/manifest.json) records the reason
for each of the 66 exclusions.

| Reason | Records |
| --- | ---: |
| Block string printing | 43 |
| Lone UTF-16 surrogates outside Blood strings | 8 |
| JS Source branding or location offset constructor | 5 |
| Experimental fragment arguments | 3 |
| JS object branding | 2 |
| Custom lexer and token links | 2 |
| Nonstandard empty selection set option | 1 |
| UTF-16 offset inside a surrogate pair | 1 |
| Empty JS batch position helper | 1 |

## Runtime evidence

Run from the root with BLOOD_NO_VERDICT_CACHE=1 and BLOOD_TEST_TIMEOUT_MS=60000.

```sh
blood check
blood lint
blood test
blood test --release
blood test --asan
blood test --ubsan
blood test -k 'fuzz parser' --seeds 0:512
sh tests/upstream/fuzz.sh 500
python3 -B tests/upstream/test_check.py
python3 -B tests/upstream/check.py
python3 -B tests/upstream/check.py --release
node tests/upstream/differential.mjs .blood/reference 1701
```

Debug, release, ASan and UBSan each passed 466 tests. Both native fuzz
tests passed 512 seeds each. The VM completed 500 cases. All 256
differential comparisons passed. With --inject, exactly diff_1 failed
on both attempts with the same input and root mismatch. No genuine
mismatch required a parser fix. See the [benchmark baseline](performance.md)
for workload sizes and timing. Repeat these checks if the parser changes.

## Document tools verification

The document tools add 36 tests to the 466-test suite. They leave the
upstream inventory and its witnesses unchanged. A clean workspace using
Blood 0.0.20 (#9858feae) and Node 22.24.0 passed all 502 tests in debug,
release, guarded, ASan and UBSan builds. The six [consumer examples](../README.md#examples)
also passed with empty capability grants. Both upstream audits retained
392 applicable records, 111 named productions and 21 SDL families.

The two parser fuzz tests each passed 512 seeds. The VM completed 500
UTF-8 fuzz cases and all 256 pinned differential comparisons passed.
The new tests also passed directly on the VM. They exercise a 1,000-fragment
chain, a long cycle and 64 consecutive diamonds, with exact budget checks.
Run the following alongside the commands above.

```sh
sh tests/consumer.sh
blood test --guard
blood test --engine vm -k 'ast access' -k 'locations ' -k 'document report' \
    -k 'source set' -k 'document index' -k 'reachability'
```

See the [clean build and parser measurements](performance.md#document-tools-comparison)
for the comparison against the pre-change revision.

## Source coverage

- Production line coverage remains unmeasured.
- Production branch coverage remains unmeasured.

Blood 0.0.20 rejected blood test --coverage. In an isolated package, a
function returned 1 for true and 2 otherwise. Running just the true case
and then both cases with blood test --json changed the pass count from
one to two. Neither report included source counters or produced profraw
or gcda files. Repeat this control when instrumentation becomes available
and confirm that it identifies the initially missed return and branch
before reporting percentages. Grammar examples cannot establish either
metric.
