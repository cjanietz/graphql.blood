# Public API for the 0.1.0 candidate

Use the graphql namespace from a consumer package. Each parser consumes one
complete UTF-8 input and returns Result<Tree, Diagnostic>. The first error
ends parsing. No schema, filesystem, network or grants are required.

| Input | Default call | Explicit options |
| --- | --- | --- |
| Operations, fragments, SDL or mixed document | `parse(text)` | `parse_with(text, opts)` |
| Value allowing variables | `parse_value(text)` | `parse_value_with(text, opts, false)` |
| Constant, including nested values | `parse_const_value(text)` | `parse_value_with(text, opts, true)` |
| Type reference | `parse_type(text)` | `parse_type_with(text, opts)` |
| Schema coordinate | `parse_schema_coordinate(text)` | `parse_schema_coordinate_with(text, opts)` |

Coordinates such as `User.posts(first:)` reject whitespace and comments.
The syntax target is the September 2026 grammar. Parsing does not establish
type validity, execute operations or support experimental fragment arguments.
See [conformance](conformance.md) for exclusions and measured results.

## Options

| Field | Default | Meaning |
| --- | --- | --- |
| source | GraphQL request | Name used in diagnostics |
| locations | true | Attach spans to nodes |
| max_bytes | 2^64 - 1 | Entire UTF-8 input |
| max_tokens | 2^64 - 1 | Significant tokens, excluding sentinels |
| max_comments | 2^64 - 1 | All comments, including trailing comments |
| max_depth | 64 | Combined active selection sets, list types and list or object values |

Limits are inclusive. Values above 64 cannot raise the depth ceiling.
Set finite byte, token and comment budgets for untrusted requests.

## Export review

The parser functions and Options above, the [tree types](ast.md) and
[diagnostic types](diagnostics.md) account for the public declarations.
The standalone position helper was absent from the README. Keep it available
pending review of its long-term API status. Cursor, lexer internals and
test helpers are private. This candidate makes no changes to exports.
