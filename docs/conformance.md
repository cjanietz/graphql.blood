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

## Printer verification

Run `blood test -k 'printer '` in debug and again with `--release`. The
offline suite compares fixed bytes and test-only SHA-256 digests for a
111-byte operation and a 155-byte document spread across files. The
round-trip check preserves child roles, order, exact numbers and decoded
values. It ignores spans and the quoted versus block notation flag.
Separate before-and-after snapshots keep those details to detect edits.

The [evidence checker](../tests/upstream/check.py) requires 43 distinct
uncached printer tests. Its inventory stays separate from the 392 applicable
parser records, 111 named grammar productions and 21 SDL families. Removing
the Profile fixture from the passing names identifies that missing case
even with the parser inventory intact.

| Native tests | Cases | Evidence |
| --- | ---: | --- |
| [Writer](../tests/print_tests.blood) | 3 | Version, inclusive limits and issue origins |
| [Literals](../tests/print_literals_tests.blood) | 11 | Exact tokens, controls, collections and type wrappers |
| [Executable syntax](../tests/print_executable_tests.blood) | 10 | Headers, ordering, fragments, constant positions and malformed nodes |
| [Fixed documents](../tests/print_fixtures_tests.blood) | 6 | Bytes, digests, aliases, bindings and file order |
| [Operations](../tests/print_operation_tests.blood) | 8 | Graph parity, selection, partial failures and retry |
| [Stress](../tests/print_stress_tests.blood) | 5 | Chains, diamonds, escaped output and depth ceiling |

The stress cases include a reverse-ordered chain of 1,000 fragments and
64 consecutive diamonds with 193 fragments and 257 spread sites. Both
fit at selection depth one. Repeated calls compare the entire first-use
order, fail one site short and succeed at the exact allowance. Other tests
exercise a 65,538-byte escaped literal, depth 64 and constructed level 65,
including an over-deep sibling of the requested operation.

The [optional reference check](../tests/upstream/README.md#printer-comparisons)
adds 12 comparisons to the 256 parser inputs. An injected float change
failed only `wire_0` on both runs with seed 1701. The input, candidate and
version records matched.

With Blood 0.0.20 (#9858feae) and Node 22.24.0, a clean copy passed all
545 tests in debug, release, guarded, ASan and UBSan builds. The seven
external examples passed with empty grants. Each parser fuzz test passed
512 seeds, the VM completed 500 arbitrary UTF-8 cases and all 268 reference
comparisons passed. The following VM run passed all 79 document-tool
and printer tests. The chain and its reprint have separate VM budgets.

```sh
blood test --engine vm -k 'ast access' -k 'locations ' -k 'document report' \
    -k 'source set' -k 'document index' -k 'reachability' -k 'printer '
```

See the [printer comparison](performance.md#printer-comparison) for the
clean client build times and parser workload measurements.

## Schema compiler verification

The [compiler inventory](../tests/upstream/check.py) requires 65 distinct,
uncached native tests under `graphql.schema.compiler `. Both debug and
release audits pass. The separate counts remain 392 applicable parser
records, 111 grammar productions, 21 SDL syntax families and 43 printer
tests. Removing the Profile result from the passing set fails only the
compiler audit. Its [negative controls](../tests/upstream/test_check.py)
also reject duplicated, unlisted, failed, skipped and cached results.

| Native tests | Cases | Evidence |
| --- | ---: | --- |
| [Entry point](../tests/compiler_tests.blood) | 5 | Ownership, limits, reports and namespaces |
| [Registry](../tests/compiler_registry_tests.blood) | 8 | All extension families, conflicts, roots and ordering |
| [Type positions](../tests/compiler_type_tests.blood) | 3 | Categories, wrappers and unresolved names |
| [Lookups](../tests/compiler_lookup_tests.blood) | 5 | Borrowed access and both Profile orders |
| [Catalog](../tests/compiler_catalog_tests.blood) | 6 | Standard names, signatures, introspection and implicit fields |
| [Directives](../tests/compiler_directive_tests.blood) | 6 | Merged uses, cycles, metadata and required inputs |
| [Constants](../tests/compiler_value_tests.blood) | 9 | Scalar policies, coercion, objects and OneOf |
| [Inputs](../tests/compiler_input_tests.blood) | 4 | Finite values and omitted default dependencies |
| [Interfaces](../tests/compiler_interface_tests.blood) | 7 | Inheritance, covariance, subtype and overlap |
| [Graph and limit tests](../tests/compiler_stress_tests.blood) | 12 | 1,000-type chains, 64 shared diamonds and exact work allowances |

The chain ending in a scalar uses 7,006 units. With defaults it uses
9,004 units. The diamonds cost 1,677 units for required edges and 2,441
for defaults, including 382 omission checks and 382 activated dependencies.
At one unit less the same file, line and excerpt fail in either input
order. Closing a chain yields one report with 999 related sites. Each
default-chain order runs in its own VM allocation budget. The parser
depth ceiling remains 64.

A fresh package containing only Blood sources, tests and examples passed
610 native tests with no Node on PATH, no reference checkout and no server.
All eight [standalone examples](../README.md#examples) passed with empty
dependency grants. The [optional schema comparisons](../tests/upstream/README.md#compiled-schema-comparisons)
cover 20 inputs including seven explicit differences from the pinned
reference. Injecting a widened return type twice produced identical replay
records for just `profile_root_first`.

With Blood 0.0.20 (#9858feae) the full 610-test suite also passed debug,
release, guarded, ASan and UBSan runs. The VM passed the existing 79
document-tool and printer tests plus all 65 compiler tests. Each native
parser fuzz test passed 512 seeds and the VM completed 500 arbitrary UTF-8
cases. Node 22.24.0 reproduced the baseline 256 parser and 12 printer
comparisons. The parser and printer negative controls isolated `diff_1`
and `wire_0` respectively on two runs each.

Run these commands alongside the [runtime checks](#runtime-evidence)
and the [printer checks](#printer-verification).

```sh
blood test --engine vm -k 'compiler '
node tests/upstream/schema-differential.mjs .blood/reference
```

See the [compiler measurements](performance.md#schema-compiler-comparison)
for compilation, repeated lookups and parser-only costs.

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

## Executable validation

Both uncached debug and release audits passed 136 named validation tests.
They run independently of the 392 applicable parser cases, 111 grammar
productions, 21 SDL syntax families, 43 printer tests and 65 compiler tests.
The [control inventory](../tests/upstream/check.py) requires a passing and a
failing document for each of 27 specified executable rules, including the
four graph rules. The [native fixtures](../tests/validation_rules_tests.blood)
preserve all 29 server outcomes, comprising the 27 rejecting controls and
two more accepted operations. The 27 positive controls are additional.

Six named client cases cover nested aliases, compatible exclusive aliases,
incompatible wrappers, aliased subscription introspection, conditional roots
and a nullable OneOf member variable. The remaining 74 tests cover positions,
declarations, scalar policy, ownership, tooling records, graph and comparison
limits, Profile and the two reviewed reference differences. The schema audit
owns the invalid OneOf declaration. The four experimental delivery rules,
recommended introspection-depth policy and execution are outside this scope.

Removing just `validation accepts KnownArgumentNames` in a disposable copy
failed both debug and release audits with that single missing name. The
[audit tests](../tests/upstream/test_check.py) also reject duplicate,
skipped, cached, failed and unexecuted evidence for either control of every
family. No upstream or sibling checkout is required to run the native suite.

The [optional operation validation comparison](../tests/upstream/README.md#executable-validation-comparisons)
ran 100 cases with seed 1701. The only expected differences were the
OneOf member with a compatible non-null default and equal decoded block
and quoted strings. The injected `seed_0` mismatch was detected and
reproduced from its saved inputs.

With Blood 0.0.20 (`9858feae`), debug, release, guarded, ASan and UBSan
runs each passed 747 tests. A disposable package containing only root and
test Blood files passed all 747 with no Node on PATH. The nine public
examples passed in an independent client with empty grants. Both native
parser fuzz tests passed 512 seeds and the VM completed 500 arbitrary UTF-8
cases. The pinned checks also passed 256 parser, 12 printer and 20 schema
cases, including the seven previously reviewed schema differences.

Run these in addition to the [runtime checks](#runtime-evidence) and
[compiler checks](#schema-compiler-verification).

```sh
blood test --guard
blood test --engine vm -k 'validation '
node tests/upstream/validation-differential.mjs .blood/reference 1701
python3 -B tests/bench_validation.py
```

All 136 validation tests passed on the VM. It has a 64 MiB per-test
allocation budget. The [chain tests](../tests/validation_limits_tests.blood)
give each 1,000-fragment validation its own budget. Two parallel branches
exercise 128 child comparisons plus the leaves in the ordinary suite.
The [release preflight](../tests/bench_validation.py) runs the same
success, conflict and two exhaustion checks at 1,000 levels on each
branch, where parsing alone can exhaust a single VM test's budget.

## Operation analysis

The [native inventory](../tests/upstream/check.py) checks 41 cases across
five capabilities. The [negative controls](../tests/upstream/test_check.py)
remove one result per capability while leaving the full validation inventory
intact. They also reject duplicate, unlisted, cached and incomplete evidence.

| Capability | Cases | What the tests check |
| --- | ---: | --- |
| Operation plans | 3 | Validation boundary, selection and ownership |
| Dependencies | 5 | Spreads, bindings, schema uses, tooling and source origins |
| Response shapes | 9 | Profile bytes, wrappers, order, covariant fields, nested aliases and discriminators |
| Selection conditions | 8 | Truth tables, parent coverage, inactive selections and mutation order |
| Analysis limits | 16 | Exact counters, retained failures, chains, shared joins and alias growth |

The [optional comparison](../tests/upstream/README.md#operation-analysis-comparisons)
matched all 21 cases against GraphQL.js v17.1.0. It distinguishes missing
keys from explicit nulls, checks all four repeated-spread assignments
including their order around another field, all eight nested directive
assignments, both concrete aliases and child selections with and without a
discriminator, and both mutation resolver orders. The injected missing
`viewer.label` was detected and replayed from its saved fixture. The clean
comparison passed again. Exact coordinates and inactive selections remain
native assertions because execution only exposes active results.

```sh
blood test -k 'analysis '
blood test --engine vm -k 'analysis '
node tests/upstream/analysis-differential.mjs .blood/reference
```

The [Blood 0.0.20 contributor checks](https://github.com/cjanietz/graphql.blood/blob/v0.1.0/CONTRIBUTING.md) passed in a clean copy without
Node or a sibling package. All 788 native tests passed in debug, release,
guarded, ASan and UBSan builds. The ten [public examples](../README.md#examples)
passed with empty capability grants. A second package containing just the
root Blood files and native tests also passed all 788 tests. Removing the
Profile acceptance test in a disposable copy made the debug and release
audits each report exactly that missing case.

Both native parser fuzz tests passed 512 seeds each. The VM completed 500
UTF-8 fuzz cases. The document and printer filters selected 82 passing
tests on the VM. All 65 compiler, 136 validation and 41 analysis tests
also passed there. The [fragment chain tests](../tests/analysis_stress_tests.blood)
give each attempt its own VM allocation budget. Both indexed and hand-built
chains succeed with 1,000 spread visits and fail on the last edge at 999.

The existing pinned comparisons passed 256 parser, 12 printer, 20 schema
and 100 validation cases with only the seven reviewed schema differences
and two reviewed validation differences. See the [planning and validation
measurements](performance.md#operation-analysis) for time and allocation costs.

## Introspection import

The [independent import inventory](../tests/upstream/check.py) covers 74
native cases. The suite uses in-memory schemas and has no producer or
server dependency. It compares both Profile SDL file orders with bare and
wrapped snapshots. The same indexed and detached operations produce the
111-byte version 1 document. Missing `User.posts(first:)` retains the
correct declaration, including when the executable and JSON have the same
name and start offset.

[Validation and analysis integration](../tests/import_integration_tests.blood)
covers OneOf input, repeatable directives, filtered deprecated arguments,
nullable and conditional fields, concrete branches and deprecation
observations through repeated spreads. Both downstream APIs were available
and exercised. No integration checks are pending.

### Optional producer verification

The [comparison driver](../tests/upstream/README.md#introspection-comparisons)
ran with Node 22.24.0 and GraphQL.js 17.1.0 at
`a58e1fb9c38e3483ee7ac9380e11cd1715ebe5e6`. All ten cases matched their
reviewed expectations. The reference advertises an extra
`FRAGMENT_VARIABLE_DEFINITION` value. Both modes retain a notice and keep
that value out of the local catalog. The older server fixture requires ten
normalizations in compatible mode and fails in strict mode. A default
query can omit behavioral flags and filter the deprecated argument. An
otherwise complete query selecting only active arguments also loses it
without a detectable omission. Both modes rejected the shallow query.

A changed source pin failed before loading the reference. Two `--inject`
runs each exited 1 with only `profile_full` at `User.posts` differing.
Their 30,775-byte reports were identical. Offline replay reproduced the
expected `[Post]` versus actual `[Post!]!` discrepancy. These optional
checks contribute no cases to the native inventory.

The existing comparison suites also ran against that checkout.

```sh
node tests/upstream/differential.mjs .blood/reference 1701
node tests/upstream/schema-differential.mjs .blood/reference
node tests/upstream/validation-differential.mjs .blood/reference 1701
node tests/upstream/analysis-differential.mjs .blood/reference
```

All 256 parser, 12 printer, 20 schema, 100 validation and 21 analysis
comparisons matched expectations. The seven reviewed schema differences
and two reviewed validation differences were unchanged.

### Native runtime verification

The host was an Apple M4 Max running macOS 27.2.1 arm64, Blood 0.0.20
(`9858feae`, store `c0ae8ad1`), Apple Clang 21.0.0 (`clang-2100.4.1.1`)
and Python 3.9.6. Both settings below applied to the [Blood 0.0.20 contributor checks](https://github.com/cjanietz/graphql.blood/blob/v0.1.0/CONTRIBUTING.md)
and the additional runtime checks.

```sh
export BLOOD_NO_VERDICT_CACHE=1 BLOOD_TEST_TIMEOUT_MS=60000
blood test --engine vm -k 'import '
blood test --engine vm -k 'graphql.schema.compiler ' -k 'graphql.validate.validation ' -k 'graphql.analyze.analysis '
for mode in guard asan ubsan; do
  blood test "--$mode" -k 'import '
  blood test "--$mode"
done
blood test -k 'fuzz parser' --seeds 0:512
sh tests/upstream/fuzz.sh 500
python3 -B tests/bench_introspection.py
```

The contributor checks ran in a clean package without Node, OpenSpec,
a reference checkout or sibling projects. `blood check` passed and lint
reported no findings. All 862 tests passed in both debug and release.
The isolated consumer passed all 11 examples with empty capability grants.

All ten audit self-tests passed. Both audits found 74 passing import
cases, 43 printer, 65 compiler, 136 validation and 41 analysis cases.
They accounted for all 458 inventory records, with 392 passing applicable
inputs and 66 exclusions. All 111 grammar productions and 21 SDL families
had witnesses. Renaming only `import Profile analysis` in a disposable
copy made each audit fail with exactly that missing case. Source line and
branch coverage remain unmeasured.

The VM passed all 74 import cases and all 242 compiler, validation and
analysis cases. Guard, ASan and UBSan each passed the 74 focused cases
and the full 862-test suite. Both native parser fuzz tests passed 512
seeds each. The VM completed 500 UTF-8 fuzz cases.

The [chain tests](../tests/import_chain_tests.blood) use 128 vertices to
stay within the VM's 64 MiB per-test allocation budget. The [release
preflight](../tests/bench_introspection.py) repeated the checks at 1,000
vertices. Required inputs and default expansion each succeeded at the
exact work allowance, failed one unit below it and reported a finite
cycle witness for cyclic input. See the [measurements](performance.md#introspection-import)
for import and lookup costs.

## Blood 0.0.25

The 2026-12-27 checks used the v0.1.1 candidate on an Apple M4 Max,
macOS 27.2.1 arm64, Apple Clang 21.0.0 and Python 3.9.6. The
[verified distribution](https://github.com/cjanietz/graphql.blood/blob/v0.1.1/CONTRIBUTING.md) reported Blood 0.0.25 and
store vintage `e480e909`. Each environment had its own cache and home.
All runs set `BLOOD_NO_VERDICT_CACHE=1` and `BLOOD_TEST_TIMEOUT_MS=60000`.
The 56 root Blood files, including the manifest, have aggregate SHA-256
`cba835dceb7d3e366fa5abd0a716b7ca03cbb46a2188e5a299fffbd8b940cf52`.
Recompute it from the release checkout with
`git ls-files -- ':(top,glob)*.blood' | xargs shasum -a 256 | shasum -a 256`.

### Compatibility and execution

Before the fixes, the target compiler refused 182 of 862 tests in both
builds. Three analysis accessors needed a named borrow and field merging
needed a local copy of the popped frame. A reduced example reproduced all
four diagnostics in both builds. The 0.0.23 to 0.0.24 rewrite preview
proposed no edits. Separately, the VM refused the 64-level input and
output type fixture with `value clone nesting limit`. Its trace pointed
to `child_index` during schema default checking. Borrowing the parent
syntax node once before scanning its children preserved the full depth
and assertions. All five corrections are internal to function bodies.

The cold check and lint passed. Both debug and release executed the same
862 named tests with no skipped, cached or refused results. Each audit
accounted for 458 records, including 392 applicable passes and the same
66 exclusions. All 111 productions and 21 SDL families had witnesses.
The independent suites passed 43 printer, 65 compiler, 136 validation,
41 analysis and 74 import cases. All 11 audit self-tests passed. Removing,
duplicating, skipping, failing or caching the Profile import analysis
result made the audit reject the affected evidence in either build.
The audit also rejects a drop below 862 fresh results even when a missing
local test lies outside the upstream map and the totals agree.

Profile retained its ordered keys, wrappers and conditional shapes with
SDL and saved introspection sources, using indexed and detached documents.
The [wire fixtures](../tests/print_fixtures_tests.blood) retained both
SHA-256 digests and lengths of 111 and 155 bytes. A 110-byte limit still
raised `PRINT_BYTE_LIMIT`. Missing `User.posts(first:)` retained
`MISSING_ARGUMENT` and its related SDL or JSON origin. The tests also
checked Unicode and CRLF positions and owned diagnostics after teardown.
The separate workspace and a local Git install each passed all eleven
client examples with no grants. The Git client repeated them offline with
an unchanged lock. These checks cover the examples, leaving downstream
application builds to their maintainers.

Blood 0.0.25 rejected `blood test --coverage`. The [missed-branch probe](../tests/upstream/README.md#source-coverage-probe)
ran one and then both paths in fresh databases without producing LLVM
profiles. Production lines and branches remain unmeasured.

### Runtime checks

Guard, ASan and UBSan each passed all 862 tests and a separate run of
the 74 import cases. No run reported a sanitizer finding or timeout. The
VM passed 82 document and printer cases, 242 compiler, validation and
analysis cases, and 74 imports. Both native parser fuzz tests completed
512 seeds each. The VM completed 500 UTF-8 fuzz cases.

Run these checks in the [isolated Blood 0.0.25 environment](https://github.com/cjanietz/graphql.blood/blob/v0.1.1/CONTRIBUTING.md) after
the ordinary suite.

```sh
for mode in guard asan ubsan; do
  blood test "--$mode"
  blood test "--$mode" -k 'import '
done
blood test --engine vm -k 'ast access' -k 'locations ' -k 'document report' \
  -k 'source set' -k 'document index' -k 'reachability' -k 'printer '
blood test --engine vm -k 'graphql.schema.compiler ' \
  -k 'graphql.validate.validation ' -k 'graphql.analyze.analysis '
blood test --engine vm -k 'import '
blood test -k 'fuzz parser' --seeds 0:512
sh tests/upstream/fuzz.sh 500
```

### Reference comparisons

Node 22.24.0 used GraphQL.js v17.1.0 at the [pinned revision](../tests/upstream/REVISION).
All five checksum lists verified. The [comparison drivers](../tests/upstream/README.md)
ran in a separate checkout with the same library sources.

| Group | Cases | Result |
| --- | ---: | --- |
| Parser, seed 1701 | 256 | All matched |
| Printer | 12 | All matched after reparsing |
| Schema | 20 | Seven documented differences, no others |
| Validation, seed 1701 | 100 | Only `oneof_default` and `block_string` differed |
| Analysis | 21 | All matched |
| Introspection | 10 | All strict and compatible expectations held |

Each injected failure produced one discrepancy. The parser, printer,
schema, validation, analysis and introspection replays reproduced
`diff_1`, `wire_0`, `profile_root_first`, `seed_0`, `nullable_true` and
`profile_full`, respectively. The seeded runs used 1701. Two further
introspection injections produced byte-identical reports. Every group
returned to the results above when the injection was removed.

## Blood 0.0.26

The 2026-12-28 verification used the `graphql` v0.1.1 sources at
`30fbbfd4ea0c5a1f53e56c1f64cb845a2b76735c` on an Apple M4 Max running
macOS 27.2.1 arm64, Apple Clang 21.0.0 and Python 3.9.6. Both the local CI
setup and the contributor commands verified the macOS arm64 archive and
cold-checked Blood 0.0.26 (`26b18274`) with its sealed store (`33f2e756`).
Disposable preflight controls rejected a wrong checksum, wrong compiler,
and missing, disabled and incompatible stores. The native tests ran
with verdict caching disabled and a 60-second timeout.

### Compatibility and execution

The 0.0.25 to 0.0.26 migration preview proposed zero source edits. Its two
notes identify stricter JSON token boundaries and a storage change in the
diagnostic heap. The focused run passed six tests. A disposable public
import probe for `{"extensions":["ok"x]}` reported `INTROSPECTION_JSON` at
byte 19, column 20. Both heap replacement tests passed. Lint passed with
one `unmarked_copy` advisory on `SpreadUse`, which retains its declaration.

The 11 audit self-tests passed. Both debug and release executed 862 fresh
native tests. Each audit accounted for 458 reference inventory records,
including 392 applicable passes and 66 exclusions. All 111 named grammar
productions and 21 SDL families had witnesses. The independent suites
passed 43 printer, 65 schema compiler, 136 validation, 41 analysis and
74 introspection import cases. The Profile fixtures retained both exact
wire digests and lengths of 111 and 155 bytes, `PRINT_BYTE_LIMIT` at 110
bytes, and `MISSING_ARGUMENT` with the original SDL or snapshot origin.
Production line and branch coverage remain unmeasured.

The new CLI rejected a `0.0.25` root manifest pin and checked the same
temporary client successfully with a `0.0.26` pin. The separate workspace
client passed all 11 public examples. A fresh Git client installed
`graphql` v0.1.1 at the commit above with package hash
`blake3:c10d61b7de005b5de7fbd7e22e6ab111baf5a55817fc3f5ce0ad5524fcc7109c`,
empty dependencies and capability grants, and FFI disabled. All 11 Git
client examples passed in debug and in a frozen offline release run with
an identical lockfile. [Published v0.1.1](https://github.com/cjanietz/graphql.blood/releases/tag/v0.1.1)

### Runtime and reference checks

Separate guarded, ASan and UBSan runs each executed and passed all 862
tests. The VM passed all 74 focused import tests. The two native parser
fuzz tests completed 512 seeds each, and VM fuzzing completed 500 cases.

Node 22.24.0 used GraphQL.js v17.1.0 at the [pinned revision](../tests/upstream/REVISION).
All five checksum lists verified. The 419 comparisons met their reviewed
expectations across 256 parser, 12 printer, 20 schema, 100 validation, 21
analysis and 10 introspection cases. The results included the seven
documented schema differences and the two documented validation differences.

The scheduled benchmark command passed all 22 preflight tests and completed
all 22 workloads at `-O3` with seven samples on the same host. Median time
for the 19-byte small query was 279.6 ns per iteration with locations off
and 283.5 ns with locations on. The run overlapped other verification and
serves as a benchmark smoke check. These results came from local macOS
arm64 runs. The updated workflow still awaits a hosted CI run.
