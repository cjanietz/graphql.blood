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
