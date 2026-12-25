# Reference cases

GraphQL.js v17.1.0, copyright GraphQL Contributors. See LICENSE for the
terms covering translated tests and fixture material. The September 2026
GraphQL specification governs stable syntax.

From the project root, refresh in an isolated directory with Node 22.24 or compatible.

```sh
rev=$(cat tests/upstream/REVISION)
mkdir -p .blood/reference
curl -fsSL "https://codeload.github.com/graphql/graphql-js/tar.gz/$rev" | tar xz -C .blood/reference --strip-components=1
(cd .blood/reference && shasum -a 256 -c ../../tests/upstream/SHA256SUMS)
npm install --prefix .blood --ignore-scripts chai@6.2.2
node tests/upstream/collect.mjs .blood/reference > .blood/cases.json
```

The collector executes the original assertions synchronously and records
each call to a language entry point, including repeated calls, loop iterations,
constructor inputs and batched location arrays. A type-only test has one
structural entry. Multiple checks on one returned value stay together.
The unmodified Node runner passes all 189 declarations. The resulting 458
records include runtime-specific cases for explicit review.

| Suite | Declarations | Inputs |
|---|---:|---:|
| lexer | 24 | 195 |
| parser | 71 | 101 |
| schema-parser | 46 | 53 |
| blockString | 25 | 59 |
| kind | 2 | 2 |
| location | 15 | 39 |
| source | 2 | 5 |
| schemaCoordinateLexer | 4 | 4 |

For a new release, verify the tag commit, review changed call sites and helper
imports, regenerate hashes and compare inventories by file, title, operation
and input before adopting any new IDs. Review changed expectations separately.

The production checklist uses the 111 distinct production names in Appendix C
of the September 2026 specification, grouping Const variants by name. Map all
alternatives to passing tests in manifest.json. Run python3 -B tests/upstream/check.py
to run native tests without the verdict cache and audit the mappings.

Place native cases in tests/*_tests.blood under namespace graphql. Embed
GraphQL as escaped Blood string literals (including escaped dollar signs).
Give each reference test its case ID and map the full name printed by
blood test --list. No test-time file grants are required.

## Source coverage probe

Blood 0.0.20 rejects `blood test --coverage`. In a scratch package define
`fn sign(x: bool) -> u64 { if x { 1 } else { 2 } }`. Test sign(true) alone,
then add sign(false) and repeat with a fresh database.

```sh
LLVM_PROFILE_FILE="$PWD/test-%p.profraw" BLOOD_NO_VERDICT_CACHE=1 blood test --db "$PWD/probedb"
find . -name '*.profraw'
```

One and then two tests passed. Neither produced LLVM profiles. The test
driver offers no source mapping switch. Production line and branch coverage
are both unmeasured. Build PGO counts do not establish Blood source coverage.

Run `node tests/upstream/generate.mjs .blood/reference` to refresh native cases
after reviewing the inventory. Run `node tests/upstream/differential.mjs .blood/reference 1701`
to compare 256 seeded parser inputs and 12 printer fixtures in a disposable
package. Use the same seed to
replay differences recorded in build/differential.json. Append --inject to
exercise the failure path with one deliberately incorrect reference tree.

Use `blood test -k 'fuzz parser' --seeds 0:512` for deterministic mutations,
and replay a single case with `blood test -k 'fuzz parser' --seed 71`.
Run `sh tests/upstream/fuzz.sh 500` for VM-only arbitrary UTF-8 search.
For a VM failure, copy the template into the same scratch package as the
script and run the Blood rerun command from its output with the replay token.
Keep minimized failing inputs as permanent native regressions.

## Local printer evidence

The 43 [printer cases](../../docs/conformance.md#printer-verification)
live under `graphql.print`. Add their test name suffixes to `PRINTER_CASES`
in [check.py](check.py). The checker requires a fresh completed result for
each case and reports missing, failed or unlisted names. The parser
manifest and its block-string printing exclusions stay unchanged.

## Local schema evidence

The initial audit with `blood test --list` found these grouped checks.
The family tests supplement them with independent tree and position assertions.

| Families | Existing native checks | Gap |
| --- | --- | --- |
| Schema, scalar, object, interface, union, enum, input and directive definitions | mixed schema and executable, directives on directives and stable locations, malformed delimiters terminate in each grammar | Nested roles, defaults and precise rejection positions |
| Extensions of the same eight kinds | extension content | Individual addition trees and missing-content positions |
| Type, member, argument, directive and directive argument coordinates | coordinate examples | Component roles and exact failure positions |

Each family maps to two native names, `graphql.<family> tree` and
`graphql.<family> rejection`, for example `graphql.union extension rejection`.
The checker looks for both in fresh test results, separately from the pinned
inventory. To verify assertion sensitivity, change the expected nested default
in `nested_sdl_tree` from 10 to 11 and run `blood test -k 'object definition'`.
Only the tree case should fail. Restore it, then change the expected truncated
field offset in the rejection case from 11 to 10. Only the rejection should
fail. Restore both and rerun the checker.

## Runtime replay

The matrix includes paired variable and constant inputs and extra nested
queries. On failure, preserve build/differential.json before another run.
Match the recorded Blood and Node versions, parser revision, generator SHA-256
and pinned reference revision. Run the differential command above with the
recorded seed, adding --inject only when injected is true. Compare inputs
by id, op and args. Parser defaults include locations. Injecting swaps the
first expected document root for a field, so the comparison must fail.

### Printer comparisons

The [printer runner](print-differential.mjs) generates temporary Blood
tests that write each result as a JSON string to captured standard output.
Only that temporary harness uses host output. The pinned GraphQL.js parser
reads the actual printed bytes with locations disabled. For operations,
the expected tree selects `Pick` and lists the required fragments by name
in first-use order independently of file order. The comparison ignores
block notation while preserving decoded content, numeric spelling, child
order, defaults, wrappers and empty selection sets. It covers values,
types, descriptions, 64 arguments and six permutations of three fragments.
The native fixtures remain the authority for exact wire bytes.

```sh
node tests/upstream/differential.mjs .blood/reference 1701
node tests/upstream/differential.mjs .blood/reference 1701 --inject-printer
```

The second command should exit 1. It changes `1.00e+3` to `1000.0`
before the reference reparse. Expect only `wire_0` to fail and all 256
parser cases to pass. Preserve `build/differential.json` before replay.
Match the versions, seed and both generator hashes and repeat the command
with `--inject-printer` when `injectPrinter` is true. Compare the recorded
input, fragment order and candidate text. Rerun without injection for
12 passing comparisons. Keep intentional failures separate from genuine
reproducers.

The native grammar test derives every mode and mutation from the same
seed. Replay with blood test -k 'fuzz parser grammar' --seed 71, replacing
71 with the failing seed. It compares default and span-free results.

Run blood test -k runtime --timeout 60 in debug and again with --release.
The 60-second per-test budget covers the boundary triplets and 64 cycles
of parsing and discarding a 128-definition schema and its malformed variant.
For full memory and undefined-behavior checks run blood test --asan and
blood test --ubsan separately with BLOOD_TEST_TIMEOUT_MS=60000.
