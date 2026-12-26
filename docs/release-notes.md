# graphql.blood v0.1.0

The first tagged release brings GraphQL parsing, printing, schema loading,
validation and operation analysis to Blood with no runtime dependencies.
You can check a multi-file query against a local schema and inspect the
response shape without running a GraphQL server.

## Install

Use Blood 0.0.20 and Clang 16 or newer. From your client package, run

```sh
blood pkg add github:cjanietz/graphql.blood --name=graphql --tag=v0.1.0
blood pkg lock
```

## Working with an operation

1. [Parse a query](../examples/query.blood.example) or [index named documents](../examples/documents.blood.example)
   to follow fragment spreads across files. Diagnostics retain the source names.
2. [Print one operation](../examples/printing.blood.example) with its reachable
   fragments. The printer produces deterministic UTF-8 using format version 1.
3. [Compile SDL](../examples/compiled_schema.blood.example) or
   [import saved introspection JSON](../examples/introspection.blood.example).
   Both produce the same schema API.
4. [Validate the document](../examples/validation.blood.example), then
   [inspect a response shape](../examples/analysis.blood.example) with its
   variables, conditional fields, nullability and concrete branches.

## Compatibility and limits

The parser targets September 2026 GraphQL syntax. Schema validation is a
separate step. Query execution and experimental fragment arguments are
unsupported. Set [finite input and work limits](api.md#options) for untrusted
documents. GraphQL nesting is capped at 64 and import JSON at 128 open containers.

The importer defaults to strict mode. Compatibility mode records assumptions
about missing metadata. A snapshot cannot reveal deprecated members filtered
out by its producer. Use the [recommended query options](api.md#producing-a-complete-snapshot)
to include them.

## Verification

All 862 native tests passed in debug, release, guard, ASan and UBSan builds.
The [conformance review](conformance.md#introspection-import) accounts for
392 passing applicable records, 66 exclusions and 111 grammar productions
with passing examples. Source line and branch coverage remain unmeasured.
The [benchmarks](performance.md) report results on one host.

The library uses the [MIT license](../LICENSE). Imported GraphQL.js fixtures
retain their [upstream MIT notice](../tests/upstream/LICENSE).
