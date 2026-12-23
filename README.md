# graphql.blood

A dependency-free Blood parser for executable GraphQL documents, schema
definitions and extensions, standalone values, type references and schema
coordinates. It targets the [September 2026 grammar](https://spec.graphql.org/September2026/).
Parsing checks syntax only. It does not resolve types, validate a schema,
execute operations or enable experimental fragment arguments.

## Reading a query

Add the graphql package to your Blood workspace and declare
`Dep { name: "graphql", caps: [] }` in the consuming package. This example
uses a known document shape. For arbitrary documents, traverse children
by kind and role before indexing.

```blood
namespace client

test "read a query" {
    let result = graphql.parse("{ viewer { name } }")
    let .Ok(tree) = result else { assert false
        return }
    let field = tree.root.children[0].children[0].children[0]
    assert field.kind == graphql.Kind.Field
    assert tree.original(field) == .Some("viewer { name }")
    let .Err(err) = graphql.parse_with("{", graphql.Options { source: "request" }) else { assert false
        return }
    assert err.source == "request"
    assert err.position.column == 2
}
```

All entry points return `Result<Tree, Diagnostic>`. A failure carries the
first error's category, message, source name and position. The following
examples use unqualified names inside `namespace graphql`.

## Documents

```blood
assert parse("{ viewer { name } }").is_ok()
assert parse("{ viewer").is_err()
```

Use parse_with(text, Options { source: "viewer.graphql", locations: false })
to omit tree spans while retaining the source name and diagnostic position.

## Schemas and coordinates

These tests walk a known schema and locate a truncated field. With locations
disabled the same children remain available, but original slices are absent.

```blood
test "read schema example" {
    let source = "\"User\" type U { id: ID! @key } extend type U { name: String }"
    let .Ok(t) = parse(source) else { assert false
        return }
    let user = t.root.children[0]
    assert user.children[0].role == .Description
    assert user.children[0].value == "User"
    let field = user.children[2]
    assert field.role == .Fields
    assert field.children[2].kind == .Directive
    assert t.original(field) == .Some("id: ID! @key")
    let extension = t.root.children[1]
    assert extension.kind == .ObjectTypeExtension
    assert extension.children[1].children[0].value == "name"
    let .Ok(bare) = parse_with(source, Options { locations: false }) else { assert false
        return }
    compare_locations(t.root, bare.root)
}

test "schema diagnostic example" {
    let .Err(e) = parse_with("type T { f:", Options { source: "schema.graphql" }) else { assert false
        return }
    assert e.source == "schema.graphql"
    assert e.position == Position { offset: 11, line: 1, column: 12 }
}
```

```blood
assert parse("type T { f(a: Int): Int }").is_ok()
for s in ["T", "T.f", "T.f(a:)", "@d", "@d(a:)"] {
    assert parse_schema_coordinate(s).is_ok()
}
```

Coordinates permit no ignored characters, including whitespace and comments.

## Standalone inputs

```blood
assert parse_value("[1, $$x]").is_ok()
assert parse_const_value("[1, $$x]").is_err()
assert parse_type("[ID!]!").is_ok()
```

Blood uses two dollar signs to encode a literal dollar sign. Each entry
point consumes the entire input, including any trailing ignored tokens.

## Locations and budgets

Spans use zero-based UTF-8 bytes with an exclusive end. Diagnostics use
one-based lines and Unicode scalar columns. CRLF counts as one newline.
Options.max_bytes counts the whole input, max_tokens counts significant
tokens once each, and max_comments includes trailing comments. Bounds are
inclusive and default to the largest u64. Set explicit limits on untrusted input.

Each Tree owns its source and root. Inspect node.kind and node.role to
distinguish syntax and purpose, then walk node.children in source order.
Tree.original(node) returns the original spelling when spans are enabled.
Numeric values remain strings to preserve precision.

Options.max_depth defaults to 64 and is capped at 64 active selections,
nested list types and list or object values combined. Lower it for smaller inputs.

Use parse_type_with and parse_schema_coordinate_with to pass options.
For standalone values, parse_value_with(text, options, constant) accepts a
Boolean that forbids variables recursively when true.

## Development

Use Blood 0.0.20 and Clang 16 or newer. On Apple silicon, the CI workflow
shows how to download and verify the pinned Blood archive. Keep the extracted
`std-store` directory beside the compiler and add that directory's parent to
your `PATH`.

From the repository root, run

```sh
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
| Production lines and branches | Unmeasured with Blood 0.0.20 |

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
