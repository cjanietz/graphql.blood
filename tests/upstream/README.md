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
The audit also checks the receipt totals and requires at least 862 distinct
completed tests, including local diagnostics outside the upstream mapping.

Place native cases in tests/*_tests.blood under namespace graphql. Embed
GraphQL as escaped Blood string literals (including escaped dollar signs).
Give each reference test its case ID and map the full name printed by
blood test --list. No test-time file grants are required.

## Source coverage probe

Blood 0.0.25 rejects `blood test --coverage`. In a scratch package define
`fn sign(x: bool) -> u64 { if x { 1 } else { 2 } }`. Test sign(true) alone,
then add sign(false) and repeat with a fresh database.

```sh
LLVM_PROFILE_FILE="$PWD/test-%p.profraw" BLOOD_NO_VERDICT_CACHE=1 blood test --db "$PWD/probedb"
find . -name '*.profraw'
```

The 0.0.25 probe passed one and then two tests. Neither run produced LLVM
profiles, matching the [recorded 0.0.20 probe](../../docs/conformance.md).
The test driver offers no source mapping switch. Production line and branch coverage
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

## Local SDL syntax evidence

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

## Compiled schema comparisons

The compiler inventory in [check.py](check.py) uses the native test names
under `graphql.schema.compiler `. Ordinary Blood tests run offline. The
optional reference check needs the pinned checkout above and Node 22.24
or compatible. It checks [the schema source hashes](SCHEMA_SHA256SUMS)
before importing GraphQL.js. It needs no npm install.

```sh
node tests/upstream/schema-differential.mjs .blood/reference
node tests/upstream/schema-differential.mjs .blood/reference --inject
```

The [driver](schema-differential.mjs) parses each named file separately,
combines its definitions, builds the reference schema and calls
`validateSchema`. A disposable Blood package loads the same inputs.
Both results are checked against explicit expectations. The 20 cases
cover the two Profile orders with and without `Post`, selected signatures
and requiredness, finite inputs, default expansion and interfaces. Seven
cases require the reference to accept and the compiler to reject.

| Case | Reason for the compiler result |
| --- | --- |
| `extension_one_of` | [Input object extensions](https://spec.graphql.org/September2026/#sec-Input-Object-Extensions) cannot introduce `@oneOf`. |
| `directive_self`, `directive_input` | A [directive definition](https://spec.graphql.org/September2026/#sec-Type-System.Directives.Type-Validation) cannot reach itself directly or through an annotated argument type. |
| `builtin_scalar`, `builtin_object` | This compiler reserves built-in scalar names, including explicit `scalar String` and `type Int`. |
| `mixed` | The compiler accepts complete SDL only. Syntax loading accepts executable definitions. |
| `strict_scalar` | Strict mode needs an explicit checker for a non-null `Date` literal. |

Tool-specific messages, syntax-tree formatting, runtime scalar conversion,
experimental features and execution are outside this comparison. Native
tests separately check precise Blood codes, origins, limits and metadata.

The second command must exit 1. It changes only the observed
`User.posts` signature in `profile_root_first` from `[Post!]!` to `[Post]`.
Inspect `build/schema-differential.json` for the ordered filenames and
exact texts, expected and actual results, revision, versions, generator
hash and compiler options. Preserve that file before replay. Match these
versions and repeat the command using `--inject` only for an injected
failure. The ordinary run should print `unexpected=0`. It leaves the
last failure record intact.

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

## Executable validation comparisons

Use the pinned source checkout above and Node 22.24 or compatible. The
[driver](validation-differential.mjs) verifies `SCHEMA_SHA256SUMS` and
`VALIDATION_SHA256SUMS` before importing GraphQL.js. It runs the 27 rules
in [the validation inventory](check.py) using `specifiedRules` minus
`DeferStreamDirectiveOnRootField`, `DeferStreamDirectiveOnValidOperations`,
`DeferStreamDirectiveLabel`, `StreamDirectiveOnListField` and
`MaxIntrospectionDepth`. Each negative control also has to fail its named rule
in isolation. The Blood driver uses a temporary package for host output.

```sh
node tests/upstream/validation-differential.mjs .blood/reference 1701
node tests/upstream/validation-differential.mjs .blood/reference 1701 --inject
node tests/upstream/validation-differential.mjs .blood/reference --replay build/validation-differential.json
```

The first command runs 100 cases. The native controls include the 29
[server probes](https://github.com/cjanietz/graphql-server.blood/blob/b80c201eda2c75e2100c08a3eb8c5e5684352728/tests/reference/validation.cjs)
from `graphql-server.blood`, copyright 2026 Christopher Janietz, under
the same [MIT license](../../LICENSE). The other cases are 27 positive
controls, six client regressions, three OneOf member variants, one block
string comparison, two orders of a shared fragment and 32 generated
argument pairs. Changing the unsigned 32-bit seed changes the numeric
operands of those pairs. Native tests verify both input forms and the
exact Blood diagnostics. The cross-implementation check compares acceptance
and checks the expected Blood code on rejection.

Two individual cases require acceptance here and rejection by the reference.

- `oneof_default` follows the immediate default exception in the
  [variable position algorithm](https://spec.graphql.org/September2026/#sec-All-Variable-Usages-Are-Allowed)
  for a OneOf member. The nullable case without a default and the null
  default case must fail on both sides.
- `block_string` compares decoded text for equal quoted and block strings,
  preserving validity through the version 1 printer.

The injection command changes only the observed reference verdict for
`seed_0` and must exit 1. Preserve `build/validation-differential.json`.
It records the base revision, code hashes, runtime and reference versions,
seed, enabled rules, options, named schema and operation texts, expectations
and observations. The replay command reads those inputs directly, checks
the versions and options, reapplies the saved injection flag, and succeeds
only if it reproduces the saved failures exactly. Neither replay nor a clean
comparison overwrites the last failure file.

## Operation analysis comparisons

Run the [native audit](check.py) without any reference checkout. The five
`ANALYSIS_CASES` groups track plan selection, dependencies, response shapes,
conditions and limits independently of upstream parser cases and validation
rules. Each named native test requires a fresh, complete run.

For an optional second check, use the [pinned source](REVISION) and Node
setup at the top of this guide. GraphQL.js v17.1.0 is copyright GraphQL
Contributors under the [MIT license](LICENSE). The [comparison driver](analysis-differential.mjs)
checks the schema, validation and [execution hashes](ANALYSIS_SHA256SUMS)
before importing it. These small fixtures are local to this project.

```sh
node tests/upstream/analysis-differential.mjs .blood/reference
node tests/upstream/analysis-differential.mjs .blood/reference --inject
node tests/upstream/analysis-differential.mjs .blood/reference --replay build/analysis-differential.json
```

The driver runs `graphqlSync` against in-memory fixture values. A disposable
Blood package reads the public plan with the [test evaluator](../analysis_evaluator_tests.blood)
and a [fixture reader](analysis.blood.in). It checks active selection
order against grouped presence before comparing ordered paths, object
boundaries, scalar values, explicit nulls and mutation resolver calls.
The 21 fixed cases cover three assignments including an omitted variable,
four pairs of spread guards, eight assignments across nested directives,
two abstract branches with and without a type tag, and two mutation orders.
No server, generated client or host grant in the library is involved.

`--inject` removes the reference's selected null `viewer.label` in
`nullable_true`. Expect status 1 and exactly that mismatch. The report
stores named schema and operation text, operation name, variable values,
fixture data, options, base revision, version and source digests, injection
flag and both sets of observations. Replay reads those saved inputs,
verifies the versions and options and succeeds only when it reproduces
the same differences. A clean run and replay both preserve the last
failure report.

## Introspection comparisons

The ordinary [audit](check.py) requires a fresh native result for each
`IMPORT_CASES` entry. It runs offline. For optional comparisons, use the
pinned source checkout above and Node 22.24.0. The [driver](introspection-differential.mjs)
checks both [schema hashes](SCHEMA_SHA256SUMS) and [introspection hashes](INTROSPECTION_SHA256SUMS)
before importing GraphQL.js. It executes queries against local schemas and
sends the resulting JSON to a disposable Blood package.

```sh
node --experimental-strip-types tests/upstream/introspection-differential.mjs .blood/reference
node --experimental-strip-types tests/upstream/introspection-differential.mjs .blood/reference --inject
node --experimental-strip-types tests/upstream/introspection-differential.mjs --replay build/introspection-differential.json
```

Ten cases exercise the [recommended producer options](../../docs/api.md#producing-a-complete-snapshot),
the builder defaults in both modes, omission of `includeDeprecated` from
argument selections while keeping flags, ten wrappers with 16 or nine
selected links, and a local transformation to the older server signatures.
`buildClientSchema` provides the reference observations. Its default query
can lose OneOf, repeatability and a deprecated argument. Strict loading
rejects missing behavioral flags. Compatible loading exposes each assumed
false. Neither can discover filtered arguments. Both modes reject the
truncated reference. The reference's extra enum member stays a notice.
Only compatible mode accepts the ten older catalog differences.

`--inject` changes only the expected `User.posts` wrapper in `profile_full`
from `[Post!]!` to `[Post]`. It must exit 1 with one discrepancy. The JSON
report contains the source revision, runtime versions, driver digest,
injection flag and failures. Each failure includes the SDL, query, options,
transformation if any, exact JSON input, mode, comparison rationale,
reference and expected observations, actual observations and differing keys.
Use `--output FILE` on two injected runs and compare their bytes with
`cmp`. Replay checks the revision, driver and runtimes, then runs the saved
inputs directly without loading GraphQL.js. It exits successfully only if
the saved discrepancies recur exactly. Replay and successful comparisons
leave the failure file intact.
