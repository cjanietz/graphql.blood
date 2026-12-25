# Diagnosing a rejected input

On Err, Diagnostic.source contains the configured name and Diagnostic.message
describes the first problem. Branch on Diagnostic.kind instead of matching
English text. ErrorKind.Lexical covers invalid tokens, Syntax covers grammar
errors and Limit reports an exceeded [budget](api.md).

Position.offset is a zero-based UTF-8 byte offset. Line and column start at
one. Columns count Unicode scalars, including a single column for a tab.
CRLF advances one line. The public position(text, offset) helper scans the
prefix to compute a Position. Pass a valid byte boundary within the text.

For the incomplete input `{`, the missing selection is reported at end of
input, offset 1, line 1, column 2. Turning off node locations preserves
diagnostics. Use a request label as the source name and avoid logging raw
queries that may contain sensitive literals.

## Document reports

Source loading, indexing and reachability return `Err(DocumentReport)` on
failure. The standalone parser continues to return one `Diagnostic`.
Inspect `report.issues()` for an ordered view of the retained issues. Each
`DocumentIssue` has a stable string `code`, an error `severity`, a human-readable
`message`, a `primary` origin and ordered `related` origins. The optional schema
`coordinate` is absent for these checks. Only parser failures set `parser_kind`,
preserving the parser's category and message.

| Code | Primary origin | Meaning |
| --- | --- | --- |
| `EMPTY_SOURCE_NAME` | Empty label | A source needs a name |
| `DUPLICATE_SOURCE_NAME` | Repeated label | The name identifies multiple inputs |
| `PARSE_LEXICAL` | Parser offset | Invalid token |
| `PARSE_SYNTAX` | Parser offset | Grammar error |
| `PARSE_LIMIT` | Parser offset | Per-source limit exceeded |
| `DUPLICATE_OPERATION` | Later operation name | First definition related |
| `DUPLICATE_FRAGMENT` | Later fragment name | First definition related |
| `UNKNOWN_FRAGMENT` | Spread name | No matching fragment |
| `FRAGMENT_CYCLE` | Closing spread name | Earlier spreads on the cycle related in path order |
| `SPREAD_LIMIT` | First excess spread name | Index or reachability allowance exhausted |

`Origin.Source { name, span }` uses a half-open UTF-8 byte range in the named
file. `Origin.Label(name)` and `Origin.Synthetic` have no range. A generated
origin is distinct from a real position at byte zero. Call `report.position(i)`
or `report.excerpt(i)` for the primary location of issue `i`. For its related
location `j`, use `related_position(i, j)` or `related_excerpt(i, j)`.
Indices start at zero. These methods return `None` on absent or invalid
locations and out-of-range indices. The report retains the buffers needed
for these lookups and computes positions and excerpts on demand.

In `query Q {\r\n  f(arg: "😀") ...Missing\r\n}`, with real CRLF pairs, the
name `Missing` occupies bytes `[31, 38)` at line 2, column 18. Parser errors
use a zero-width span. For `{` in `short.graphql`, that span is `[1, 1)`
at line 1, column 2, with a present empty excerpt.

Issues sort by source name, start offset, code and finally discovery order.
The issue limit retains the first entries in this order. `report.truncated()`
indicates omitted entries. At a limit of zero an error still yields
`report.failed() == true` and an empty list.

## Duplicate fragment example

If `a.graphql` and `b.graphql` each contain `fragment Card on User { name }`,
indexing reports `DUPLICATE_FRAGMENT`. The primary location is `Card` in
`b.graphql`, bytes `[9, 13)`, line 1, column 10. The first related location
is the same range in `a.graphql`. Both excerpts are `Card`. Reversing the
inputs preserves the two locations and their order.

## Printer reports

Printing returns either complete text or `Err(DocumentReport)`. Check the
code on each retained issue. A byte or depth failure while printing an
indexed definition carries its source location. Bare values, type references
and detached documents use a synthetic origin, even if they have spans
copied from another tree. A failure to select an operation has no source
location. A zero issue budget still records failure and truncation.

| Code | Meaning |
| --- | --- |
| `PRINT_INVALID_SYNTAX` | A token, node or child is invalid in this position |
| `PRINT_OPERATION_NOT_FOUND` | No operation matched the name, or the document has no operation |
| `PRINT_AMBIGUOUS_OPERATION` | A sole-operation request matched multiple operations |
| `PRINT_BYTE_LIMIT` | The next append would exceed the UTF-8 output allowance |
| `PRINT_DEPTH_LIMIT` | A nested construct would exceed the depth allowance |

Graph failures retain their [document codes](#document-reports), including
`SPREAD_LIMIT`. Use the original index or tree to retry with different
limits. No failure publishes a partial document.

## Schema compilation

A schema error returns a failed `DocumentReport`. Compilation uses the
same [ordering and location rules](#document-reports) as source loading.
Inspect `coordinate` when the issue concerns a named declaration.
Only the loader can set `parser_kind`. Compilation retains each file
needed for a reported primary or related location once.

| Code | Meaning |
| --- | --- |
| `EXPECTED_SDL` | An operation or fragment occurs in the schema input. The primary range covers the executable definition. |
| `MISSING_QUERY_ROOT` | No query root is available. Empty input has a synthetic origin with no position. |
| `SCHEMA_LIMIT` | The first source definition or work item outside a [compilation allowance](api.md#schema-compilation). |
| `DUPLICATE_TYPE`, `DUPLICATE_DIRECTIVE`, `DUPLICATE_SCHEMA` | Repeated base in one namespace, with the original declaration related. |
| `INVALID_EXTENSION_TARGET` | Missing base or mismatched kind. A mismatched base is related. |
| `DUPLICATE_MEMBER` | A repeated field, argument, enum value, union member or implemented interface. |
| `DUPLICATE_ROOT` | A second mapping for an operation, including replacement of a conventional root. |
| `INVALID_ROOT` | A non-object root or reuse of one object for multiple operations. |
| `UNKNOWN_TYPE` | A named type reference cannot be resolved. |
| `RESERVED_NAME` | A user declaration starts with two underscores. |
| `BUILTIN_CONFLICT` | A declaration conflicts with a standard definition. |
| `EMPTY_TYPE` | A merged type lacks required members. |
| `INVALID_TYPE_POSITION` | An output was used as an input or the reverse. |
| `INVALID_UNION_MEMBER` | A union member is not an object. |
| `INVALID_INTERFACE` | A target is not an interface or an implementer violates its contract. |

For a repeated `User.name`, the extension in `posts.graphqls` is primary
even though the base in `root.graphqls` sorts later. Both `excerpt(0)`
and `related_excerpt(0, 0)` recover `name`. The coordinate is `User.name`.
An unknown `Post` inside `[Post!]!` on `User.posts` highlights just `Post`.
There is no second error about its output category.

### SDL directives

| Code | Meaning |
| --- | --- |
| `UNKNOWN_DIRECTIVE` | No matching directive definition. Its arguments are skipped. |
| `INVALID_DIRECTIVE` | The application is misplaced, repeated on a merged target, or deprecates a required input. |
| `INVALID_DIRECTIVE_ARGUMENT` | Unknown, duplicate, missing or invalid application argument. |
| `DIRECTIVE_CYCLE` | A definition or extension references the directive again, possibly through an argument type or annotation. Related locations trace the cycle. |

`@deprecated` accepts a non-null reason with a default. Explicit null
fails even though omission succeeds. A user-supplied standard directive
with an incompatible signature produces `BUILTIN_CONFLICT`.

### Schema inputs

| Code | Meaning |
| --- | --- |
| `INVALID_DEFAULT` | An invalid constant in an input field or argument default. |
| `INVALID_CUSTOM_SCALAR` | Strict mode lacked a checker or the checker rejected this literal. |
| `INVALID_ONE_OF` | An extension introduced OneOf status or a OneOf field is non-null or has a default. |
| `INPUT_CYCLE` | A required dependency or every OneOf choice prevents a finite value. |
| `DEFAULT_CYCLE` | Expanding an omitted input field repeats a default. |

For a nested mistake the primary range highlights the bad constant or
key. A missing required key highlights its containing object. The
coordinate names the declaration that owns the default or directive use.
Applications use `INVALID_DIRECTIVE_ARGUMENT` for malformed ordinary
constants. Cycle reports identify a closing dependency and retain the
other sites of one witness per cyclic component. See the
[input examples](api.md#constants-and-custom-scalars).

### Interfaces

`INTERFACE_CYCLE` identifies the reference closing an inheritance
cycle, including one introduced by an extension. Related origins trace
the path from the starting interface. A self-reference relates the
original declaration.

`INVALID_INTERFACE` identifies the implementation and relates the
contract. If `Resource` implements `Node` and `Post` lists only `Resource`,
the primary excerpt is `Resource` at coordinate `Post`. The related
excerpt is `Node` on `Resource`. List both parents explicitly.

For `items(n: Int): [Node]`, an implementation must include `n: Int`.
Changing it to `n: Int!` highlights `Int!` at `Query.items(n:)` and
relates `Int` on the interface. An extra `limit: Int! = 10` is optional.
Removing its default reports `Query.items(limit:)`. The return type may
narrow to `[Post!]!` when `Post` implements `Node`. Deprecating just the
implementation field highlights `deprecated` and relates the current
interface field. See [type relationships](api.md#type-relationships).
