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

## Operation validation

`graphql.validate.document` returns the existing `DocumentReport` on failure.
A detached operation always has synthetic sites. Copied spans confer no
ownership. Preserve the document or index to retry with different options.

| Code | Meaning |
| --- | --- |
| `INVALID_EXECUTABLE_SYNTAX` | A constructed document violates the executable grammar, including a bad child role, name, token or constant position. |
| `VALIDATION_LIMIT` | The first excess work unit or field pair, or detached syntax beyond the depth ceiling of 64. |
| `SPREAD_LIMIT` | The first excess named spread during detached preparation or semantic reachability. |
| `EXPECTED_EXECUTABLE` | A schema definition or extension occurs among the inputs. |
| `MISSING_OPERATION` | An empty set or a fragment library has no operation. The site is synthetic. |
| `LONE_ANONYMOUS_OPERATION` | An unnamed operation shares the collection with another operation. |
| `MISSING_OPERATION_ROOT` | No schema root for this operation kind. |
| `UNUSED_FRAGMENT` | No operation transitively reaches this fragment. |

Detached grammar checks precede graph resolution. A failed graph keeps its
[document codes](#document-reports) and stops semantic analysis. Semantic
errors leave `parser_kind` absent. The earliest issues in document order
survive even when discovered later. A zero issue limit still reports a
truncated failure. Related schema locations resolve against their own source
collection, including when a query has an identical filename and range.

### Selection issues

| Code | Primary site |
| --- | --- |
| `UNKNOWN_FIELD` | Underlying field name. The coordinate identifies the known parent. |
| `SELECTION_REQUIRED`, `SELECTION_FORBIDDEN` | Composite field missing a set or leaf field with a set. |
| `UNKNOWN_TYPE`, `NON_COMPOSITE_FRAGMENT` | Unknown named type or a fragment condition that cannot select fields. |
| `IMPOSSIBLE_SPREAD` | Spread name or inline condition. The related site identifies the declared condition or enclosing inline fragment. |

In `{\r\n  f(arg: "😀") missing\r\n}` with actual CRLF pairs, a schema
declaring only `Query.f(arg: String): ID` reports `missing` at bytes
`[20, 27)`, line 2, scalar column 15. An unresolved parent suppresses errors
that depend on its field signature. Independent siblings still receive checks.

### Input issues

| Code | Primary site and related information |
| --- | --- |
| `UNKNOWN_ARGUMENT`, `UNKNOWN_INPUT_FIELD` | Unknown name, with the owner declaration related. |
| `DUPLICATE_ARGUMENT`, `DUPLICATE_INPUT_FIELD` | Later name, with the first name related. |
| `MISSING_ARGUMENT`, `MISSING_INPUT_FIELD` | Field, directive or input object missing a required value, with its declaration related. |
| `UNKNOWN_DIRECTIVE` | Unrecognized directive name. Its signature is unknown. |
| `DIRECTIVE_LOCATION` | Directive name at a disallowed site, with its definition related. |
| `DUPLICATE_DIRECTIVE` | Repeated non-repeatable directive name, with the first name related. |
| `INVALID_VALUE` | Literal of the wrong kind, range, enum membership or nullability. |
| `INVALID_ONE_OF` | Object with the wrong number of entries or a null member literal. |
| `INVALID_SCALAR_LITERAL` | Non-null custom scalar literal without an accepting strict checker. |

The [consumer](../examples/validation.blood.example) loads an operation
`{ value(n:         "wrong") }` and a schema beginning with
`type Query { value(n: Int!): ID`. Both inputs are named `main.graphql`.
The `INVALID_VALUE` issue for `Query.value(n:)` and its related declaration
both span `[19, 26)`. `excerpt(0)` returns `"wrong"` including its quotes
and `related_excerpt(0, 0)` returns `n: Int!`.

### Variable issues

| Code | Primary site and related information |
| --- | --- |
| `DUPLICATE_VARIABLE` | Later declaration, with the first declaration in that operation related. |
| `UNKNOWN_TYPE`, `VARIABLE_NOT_INPUT` | Unknown or output-only named type under any wrappers. |
| `UNDEFINED_VARIABLE` | Use site, with the reaching operation related. |
| `UNUSED_VARIABLE` | Declaration without a use in this operation or its reachable fragments. |
| `VARIABLE_POSITION` | Incompatible use, with the operation's declaration and then the known schema input related. |

For a fragment calling `user(id: $id)` where `id: ID!` is required,
`query Good($id: ID!)` and `query Bad($id: ID)` produce a single position
error at the fragment variable when both spread it. The first related
excerpt is `$id: ID` from `Bad` and the second is `id: ID!` from the schema.
Invalid variable defaults use the [input codes](#input-issues).

### Field conflicts

`FIELD_CONFLICT` identifies the later alias or field name and relates the
earlier one. A nested conflict under two occurrences of `viewer` points to
the child keys, even when each child comes from a different source. For
`sound: bark` on two union branches returning `String` and `String!` the
message identifies both types. The incompatible child or leaf is reported once
per pair. An exhausted pair allowance instead produces `VALIDATION_LIMIT`
at the later key of the first comparison beyond the allowance.

### Subscription issues

| Code | Primary site |
| --- | --- |
| `SUBSCRIPTION_ROOT_COUNT` | Subscription with zero or more than one applicable root response key. |
| `SUBSCRIPTION_INTROSPECTION` | Underlying introspection name, including when aliased. |
| `CONDITIONAL_SUBSCRIPTION_ROOT` | Root `@skip` or `@include` application, including on an inline fragment or repeated spread. |

## Analysis issues

`graphql.analyze.operation` reports a single failed decision through
`DocumentReport`. A failed request publishes no partial plan and does
not affect another request on the same validated document.

| Code | Cause and primary site |
| --- | --- |
| `ANALYSIS_AMBIGUOUS_OPERATION` | `.Sole` on a collection with more than one operation. Synthetic. |
| `ANALYSIS_OPERATION_NOT_FOUND` | No exact operation name for `.Named`. Synthetic, including an empty name. |
| `SPREAD_LIMIT` | The first excess named fragment spread in the selected operation's traversal. |
| `ANALYSIS_LIMIT` | Work or retained records exhausted at an executable site. The message names the allowance. |

These errors have no parser kind. A detached site is synthetic even with
copied byte ranges. Retained excerpts of indexed sites outlive their owners.
With `max_issues: 0` the report has no issues and both `failed()` and
`truncated()` are true. A successful call can also use zero issue capacity.

With the [analysis limits](api.md#choosing-analysis-limits) for `{ id }`,
reducing work to seven or records to nine points at the field `id`.
Setting either allowance to zero points at the operation `{ id }`.
Selection errors take precedence even with zero work.

For a file `ops` containing `query A { ...F ...F } query B { ...F }`
and a file `lib` containing `fragment F on Query { ...G } fragment G on Query { id }`,
the first two spread visits in `A` reach `F` and then `G`. With
`max_spreads: 2` the next visit fails at the second `F` in `ops`.
The [retained report](../tests/analysis_limits_tests.blood) still returns
`F` from `excerpt(0)`, span `[18, 19)` and line 1, column 19 from
`position(0)` after the owners are released. Reversing the file order leaves
the site unchanged. `B` succeeds at two visits and `A` succeeds at three.

## Introspection import

`graphql.introspection.load` reports a logical source name and, when known,
a JSON Pointer through `report.json_path(i)`. A missing property uses its
expected path and the parent object's range. A present null has its own
range. Source positions refer to the original JSON buffer.

| Code | Meaning |
| --- | --- |
| `EMPTY_SOURCE_NAME` | Give the snapshot a logical name before loading it. |
| `INTROSPECTION_JSON` | Invalid JSON, an invalid Unicode escape or extra input after the first document. |
| `INTROSPECTION_DUPLICATE_KEY` | Two keys decode to the same name. The earlier key is related. |
| `INTROSPECTION_ENVELOPE` | Missing, null, ambiguous or malformed response container, or an invalid errors list. |
| `INTROSPECTION_RESPONSE_ERRORS` | A nonempty top-level errors list. Obtain a successful response before importing. |
| `INTROSPECTION_SHAPE` | A required record or property is absent, inapplicable or has the wrong kind. |
| `INTROSPECTION_LIMIT` | The input exceeds a decoding or parsing allowance. |
| `INTROSPECTION_TRUNCATED_TYPE` | A list or non-null link is missing its inner type. Recreate the snapshot with a deeper selection. |
| `INTROSPECTION_TYPE_REF` | A wrapper carries a name, non-null repeats, a named type has an inner type or the advertised kind is inconsistent. |
| `INTROSPECTION_MISSING_FEATURE` | Strict mode requires a missing behavioral flag. Regenerate the export or review the [compatible assumptions](api.md#snapshot-fidelity). |
| `INTROSPECTION_POSSIBLE_TYPES` | A supplied interface list duplicates, adds or omits an implementation, or names a non-object. |
| `BUILTIN_CONFLICT` | A supplied standard scalar, directive or descriptor conflicts with the local signature. |
| `SCHEMA_LIMIT` | The normalized declarations or shared semantic checks exceed the compiler allowances. |
| `INTROSPECTION_DEFAULT` | The decoded string is not one complete GraphQL constant. The message includes the decoded byte offset. |

For a missing `ofType` below the first field of the fourth type, the path
is `/data/__schema/types/3/fields/0/type/ofType`. The excerpt covers the
wrapper object. An explicit null produces the same path and an excerpt of
`null`. For a variable or a trailing token in a default, the excerpt is
the original quoted JSON string. A valid GraphQL literal of the wrong
declared type uses `INVALID_DEFAULT`. Unresolved names, illegal input
positions, default cycles and required input cycles keep their ordinary
[schema codes](#schema-compilation).

### Snapshot limit examples

Start with the exact [255-byte example](api.md#importing-a-saved-introspection-result)
on line 1. Change one allowance at a time. JSON count and depth failures
mark the start of the first excess value with a zero-width excerpt.
Columns are one-based.

| Allowance | Code | JSON Pointer | Column | Excerpt |
| --- | --- | --- | ---: | --- |
| `max_bytes: 254` | `INTROSPECTION_LIMIT` | None | None | Label only |
| `max_json_values: 19` | `INTROSPECTION_LIMIT` | `/__schema/directives` | 252 | Empty |
| `max_json_depth: 6` | `INTROSPECTION_LIMIT` | `/__schema/types/0/fields/0/args` | 174 | Empty |
| `compile.max_definitions: 1` | `SCHEMA_LIMIT` | `/__schema/types/0` | 96 | Whole `Query` record |
| `compile.max_work: 9` | `SCHEMA_LIMIT` | `/__schema/types/0/fields/0/type/name` | 208 | `"ID"` |

Replacing only `"args":[]` with `"args":null` gives `INTROSPECTION_SHAPE`
at the same argument-list pointer and column 174, with the excerpt `null`.
In the [fourth-record fixture](../tests/import_types_tests.blood), the
missing link gives `INTROSPECTION_TRUNCATED_TYPE` on line 1 at column 280
with excerpt `{"kind":"LIST"}`. An explicit null link moves the site to
column 304. In the [default example](../tests/import_reports_tests.blood),
the invalid GraphQL constant `3 4` gives `INTROSPECTION_DEFAULT` at
`/__schema/types/0/fields/0/args/0/defaultValue` on line 1, column 242.
The excerpt is `"3 4"`.

`json_path(i)` and `related_json_path(i, j)` refer to the issue and
related site after sorting and truncation. Pointers use `~0` for `~` and
`~1` for `/`. An empty pointer identifies the JSON root. Absence means
there is no known JSON site. An operation and schema can share a filename
and a byte offset. Their [excerpts and paths](../tests/import_reports_tests.blood)
still follow the owning input. A detached operation has a synthetic use
site and keeps its related declaration in the original snapshot.
