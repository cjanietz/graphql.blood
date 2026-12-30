# graphql.blood

[![BloodPkg](https://bloodpkg.org/badge/cjanietz/graphql.blood.svg)](https://bloodpkg.org/pkg/cjanietz/graphql.blood/)

A dependency-free GraphQL library for Blood. Parse and print operations,
build a schema from SDL or saved introspection JSON, then validate operations
and inspect their response shapes. See the [v0.1.1 release notes](docs/release-notes-0.1.1.md).

The parser targets the [September 2026 grammar](https://spec.graphql.org/September2026/).
It accepts executable documents, schema definitions and extensions, standalone
values, type references and schema coordinates. Parsing checks syntax only.
Execution and experimental fragment arguments are unsupported.

Use the optional [document tools](docs/api.md#named-source-sets) to load
named files from memory, check fragment links across files and find the
fragments used by one operation. Each location keeps its original source.
The [versioned printer](docs/api.md#executable-printing) writes deterministic
UTF-8 from parsed or constructed syntax. The [schema compiler](docs/api.md#schema-compilation)
links named SDL files and provides read-only access to the resulting schema.
The [introspection importer](docs/api.md#importing-a-saved-introspection-result)
loads a saved JSON response into the same schema API and keeps declaration
paths, reported metadata and any compatibility assumptions.
Use [operation validation](docs/api.md#operation-validation) to check a complete
indexed collection or a constructed document against that schema.
[Operation analysis](docs/api.md#operation-analysis) exposes variables,
dependencies and a typed response shape for one validated operation.

## Install from GitHub

Use Blood **0.0.26** with its bundled standard store and Clang 16 or newer.
From a new client package, add the v0.1.1 release and lock it.

```sh
blood pkg add github:cjanietz/graphql.blood --name=graphql --tag=v0.1.1
blood pkg lock
blood pkg info graphql
```

For a local workspace, clone the library beside your client package.

```sh
git clone --branch v0.1.1 --depth 1 https://github.com/cjanietz/graphql.blood.git graphql
```

### Upgrading an existing client

1. If your client pins Blood, set `toolchain: "0.0.26"` in the root
   `workspace.blood` or standalone `package.blood`. Automatic selection
   in Blood 0.0.26 refuses older checkout pins. Select the matching bundled
   standard store and start with fresh caches for the new cache format.
   [Blood toolchain selection](https://github.com/anomalyco/blood/blob/v0.0.26/docs/guide/packages.md) ·
   [Isolated verification setup](CONTRIBUTING.md)
2. For a Git dependency, use `v0.1.1` or its full commit and run
   `blood pkg fetch` to populate the fresh package cache. Review the
   commit and content hash. Expect `graphql` 0.1.1 with empty dependencies
   and capability grants and FFI disabled. A local workspace member uses
   its own files.
   For any separate version-coupled `.Blood` packages, review
   `blood pkg update --dry-run` before updating them and check the lock diff.
   With the cache populated, run `blood pkg fetch --offline` and
   `BLOOD_OFFLINE=1 blood test --frozen --release` to verify offline use.
3. Rebuild and test your application in debug and release. Compare SDL and
   saved introspection imports, schema lookups, custom scalars, validation
   codes and source origins. For generators, compare indexed and constructed
   operations, field order, conditional presence versus nullability, version 1
   bytes and persisted IDs. The examples below exercise the library boundary.
   Each application needs its own integration checks.

## Use a local checkout

From the repository root run
`sh tests/consumer.sh` to compile all eleven examples in a temporary workspace.
The test runner expects one passing check per example and removes its workspace on exit.

For your own workspace, put this checkout in a directory named `graphql`
beside your `client` package. At their common parent, set workspace.blood to
`Workspace { members: ["client", "graphql"] }`. In client/package.blood use
`Package { name: "client", deps: [Dep { name: "graphql", caps: [] }] }`.
The `.blood.example` suffix keeps client code outside the library namespace.
Copy any example into client as a file ending in `_tests.blood` and run
`blood test -k 'consumer '` from the workspace root.

## Examples

- [Read an operation](examples/query.blood.example)
- [Parse a schema, a coordinate and a type](examples/schema.blood.example)
- [Traverse fields and recover original spelling](examples/traversal.blood.example)
- [Locate a syntax error](examples/diagnostics.blood.example)
- [Limit tokens and disable spans](examples/options.blood.example)
- [Inspect types and follow a spread to a variable in another file](examples/documents.blood.example)
- [Print GraphQL syntax and handle a byte limit](examples/printing.blood.example)
- [Compile a schema and inspect a report](examples/compiled_schema.blood.example)
- [Load a saved introspection result and inspect metadata](examples/introspection.blood.example)
- [Validate operations from an index or detached tree](examples/validation.blood.example)
- [Inspect Profile and a union with optional discriminators](examples/analysis.blood.example)

These use the public `graphql`, `graphql.ast`, `graphql.print`, `graphql.schema`,
`graphql.introspection`, `graphql.validate` and `graphql.analyze` namespaces. Helpers such as `compare_locations` in the
library tests are internal. See the [API and limits](docs/api.md),
[tree guide](docs/ast.md) and [diagnostics](docs/diagnostics.md).

## Development

Follow the [contributor setup](CONTRIBUTING.md) or [CI workflow](.github/workflows/ci.yml)
to verify the exact Blood 0.0.26 archive, its sealed `std-store` and the
compiler selected by child processes. Start with a clean copy and fresh
caches. The library itself needs no package fetch, update or lock.

From the repository root, run

```sh
export BLOOD_NO_VERDICT_CACHE=1 BLOOD_TEST_TIMEOUT_MS=60000
blood -V
blood check
blood lint
blood test
blood test --release
```

## Conformance

The ordinary test suite runs offline without Node.js, OpenSpec or a GraphQL.js
checkout. The [upstream guide](tests/upstream/README.md) covers fixture refresh,
the MIT notice, reproducible fuzzing and differential testing.

| Evidence | Result |
|---|---|
| GraphQL.js v17.1.0 inventory | 458 inputs and structural records across 189 tests |
| Applicable records | 392 passing out of 392 |
| Exclusions | 66 individually documented in [the manifest](tests/upstream/manifest.json) |
| September 2026 Appendix C | 111 of 111 named productions have passing examples |
| Version 1 printer | 43 [independent native cases](docs/conformance.md#printer-verification) |
| Schema compiler | 65 [independent native cases](docs/conformance.md#schema-compiler-verification) |
| Operation validation | 136 [independent native cases](docs/conformance.md#executable-validation) |
| Operation analysis | 41 [independent native cases](docs/conformance.md#operation-analysis) |
| Introspection import | 74 [independent native cases](docs/conformance.md#introspection-import) |
| Production lines and branches | Unmeasured |

The production checklist records example coverage. It cannot establish that
every path through the implementation executed. The excluded cases cover
printing, experimental and nonstandard options, JavaScript-specific APIs,
and UTF-16 inputs or positions that cannot be represented directly in Blood.
Translations compare native scalar positions and normalized diagnostics.
The 100% line and branch targets remain unverified.

Run the additional conformance checks with Python 3.

```sh
python3 -B tests/upstream/test_check.py
python3 -B tests/upstream/check.py
python3 -B tests/upstream/check.py --release
```

See [runtime verification](docs/conformance.md) and the
[benchmark baseline](docs/performance.md) for reproduction steps and results.

## License

[MIT](LICENSE) © 2026 Christopher Janietz. Imported GraphQL.js test material
retains its [upstream MIT notice](tests/upstream/LICENSE).

For sensitive issues, follow the [private reporting instructions](SECURITY.md).
