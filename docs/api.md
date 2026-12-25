# Public API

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

## Borrowed syntax access

The `graphql.ast` functions below accept [nodes and roles](ast.md) from
`graphql`. A `view` borrows from the input node. Keep its tree alive and
unchanged while using the result. Missing matches return `None`. No source
text, spans or schema are required.

```blood
child(parent: Node, role: Role) -> Option<view Node>
member(parent: Node, role: Role, key: str) -> Option<view Node>
next_child(parent: Node, role: Role, mut cursor: u64) -> Option<view Node>
name(node: Node) -> Option<view str>
response_key(field: Node) -> Option<view str>
type_ref(node: Node) -> Option<view Node>
nullable(node: Node) -> Option<bool>
element_type(node: Node) -> Option<view Node>
named_type(node: Node) -> Option<view str>
type_text(node: Node) -> Option<str>
default_value(node: Node) -> Option<view Node>
required(node: Node) -> Option<bool>
```

`child` and `member` return the first direct match. Names are exact and
case-sensitive. Start a fresh cursor at `0u64` for each parent and role.
`next_child` advances the cursor through the original child vector in order.
Only `type_text` builds an owned string. See the [consumer example](../examples/documents.blood.example)
for alias and wrapper lookups.

## Named source sets

```blood
graphql.load_sources(inputs: Vec<SourceInput>, options: Options, max_issues: u64)
    -> Result<SourceSet, DocumentReport>
```

Supply one `graphql.SourceInput { name, text }` per in-memory document.
Names are exact, nonempty, case-sensitive UTF-8 labels. Resolve paths and
choose labels before calling. The loader rejects empty and duplicate names
before parsing. An empty vector yields an empty set. Each file must parse
independently, even when two incomplete files would form a valid document
together. There is no schema merging or resolution at this stage.

The loader uses the input name and always enables locations. The four
`Options` limits restart for each file. Bound total input size separately.
Any error withholds the set. At most the first parser error per file enters
the [report](diagnostics.md#document-reports), subject to `max_issues`.

The set owns each tree and its original text. The input buffers can go out
of scope immediately. Enumerate `0..files.len()` with `files.at(i)` in
ascending name order or use `files.source(name)` for exact lookup. Both
return `Option<view DocumentSource>`. A document exposes `name()`, `tree()`
and `root()`. The first two are borrowed, and the last returns a
`LocatedNode` holding views of both the document and its root.

Use `at(i)`, `child(role)` and `member(role, name)` on a located node to
obtain optional located children. `syntax()` borrows the underlying node.
`origin()` returns an owned [origin](diagnostics.md#document-reports).
`original()` and `position()` return optional text and start position using
that node's own file. Keep the set alive and unmoved while using these views.
The [documents example](../examples/documents.blood.example) recovers
`left` and `next` at the same offsets in two different files.

Use `graphql.LocatedNode.synthetic(node)` for generated syntax. The result
borrows the node. It and all its children report `Origin.Synthetic` with
no original text or position, even if a template supplied spans.

## Executable index

```blood
graphql.index_documents(move sources: SourceSet, max_spreads: u64, max_issues: u64)
    -> Result<DocumentIndex, DocumentReport>
```

Move the set into an index to check executable definitions across **all**
files. The index borrows no input buffers. Keep it alive while using its
operations and located nodes. `index.sources()` borrows the original set,
including SDL definitions and extensions.

| Lookup | Result |
| --- | --- |
| `index.len()`, `index.at(i)` | Number of executable definitions and optional located definition |
| `index.operation_count()`, `index.operation_at(i)` | Number of operations and optional `Operation`, including anonymous ones |
| `index.operation(name)` | Optional named `Operation` |
| `op.definition()` | Located operation definition |
| `index.fragment_count()`, `index.fragment_at(i)` | Number of fragments and optional located fragment |
| `index.fragment(name)` | Optional located fragment by name |

Enumeration starts at zero and follows source name, then source offset.
Operation and fragment names occupy separate case-sensitive tables. An
operation can share a name with a fragment. A library of fragments can
have no operations. Anonymous operations retain their original locations.

The index rejects duplicate names within either table, unknown spreads
and cycles, including those in unused fragments. It resolves forward
references under fields and inline fragments regardless of directives.
A duplicate target is ambiguous and does not also trigger an unknown-name
error. Validation against a schema, choosing an operation and evaluating
directives remain caller responsibilities.

`max_spreads` counts syntactic named spread occurrences across the collection,
including repeats. Checking the resulting graph for cycles reuses those
edges. The first excess site stops indexing before its target is resolved.
No failure returns a partial index, even with `max_issues` set to zero.

## Fragments used by one operation

```blood
op.reachable(max_spreads: u64, max_issues: u64)
    -> Result<Vec<LocatedNode>, DocumentReport>
```

Each call starts a new depth-first walk with its own allowance and visited
set. The result holds one located definition for each reachable fragment,
in order of first use. These nodes borrow from the index. Repeated spreads
remain in the original syntax. Unrelated definitions are excluded.

For example, suppose `Profile` spreads `Card`, `Details`, then `Card` again.
Both fragments spread `Name`, which has no spreads. The result is `Card`,
`Name`, `Details`. The walk charges five sites, including the repeated
`Card` and both references to `Name`. Each reached definition's outgoing
sites are visited once. A four-site allowance fails at the final `Card`
and returns a [report](diagnostics.md#document-reports). A subsequent
five-site call on the same operation succeeds.

See the [consumer example](../examples/documents.blood.example) for an
operation in `profile.graphql` whose spread leads to `$size` in
`card.graphql`. Blood string literals spell a literal dollar sign as `$$`.

## Executable printing

`graphql.print.format_version()` returns `1`. Record this number separately
from the GraphQL document. The printer returns `Result<str, DocumentReport>`.
Success transfers a complete, owned UTF-8 string to the caller. A
[printer error](diagnostics.md#printer-reports) discards all output. You can
retry with the same input and different limits.

Use `graphql.print.Options {}` for the defaults. Parsing has its own options.

| Field | Default | Inclusive limit |
| --- | ---: | --- |
| `max_bytes` | 2^64 - 1 | UTF-8 bytes after escaping, including quotes and separators |
| `max_depth` | 64 | Active selection sets, list types and list or object values combined |
| `max_spreads` | 2^64 - 1 | Named spread sites per graph pass, including repeated uses |
| `max_issues` | 1 | Retained issues, with zero still reporting failure and truncation |

An exact fit succeeds. Raising `max_depth` above 64 leaves the ceiling
at 64. Use explicit finite byte and spread budgets for untrusted inputs.
Limit aggregate input size at the caller as well.

### Values and type references

```blood
graphql.print.value(node: graphql.Node, options: graphql.print.Options) -> Result<str, graphql.DocumentReport>
graphql.print.type_ref(node: graphql.Node, options: graphql.print.Options) -> Result<str, graphql.DocumentReport>
```

Pass a standalone node or a nested value or type child. Both calls borrow
the node, ignore its incoming role and check each child in order. For a
declaration, get the type child with `graphql.ast.type_ref` first. The
printer keeps each wrapper. For example, `[[User!] ]!` becomes `[[User!]]!`.

Numbers keep their exact tokens. Booleans and null use lowercase, enums
retain their names and variable references start with one dollar sign.
Lists and objects preserve order and use a comma and one space between
items. Empty collections are `[]` and `{}`. A nonempty object has one space
inside each brace, as in `{ z: [{}, [], $v], a: null, b: false }`.

Strings always use double quotes around the decoded value. The short
escapes are `\"`, `\\`, `\b`, `\t`, `\n`, `\f` and `\r`. Other controls in
U+0000–U+001F and U+007F–U+009F use four uppercase hexadecimal digits
after `\u`. All remaining UTF-8 bytes stay unchanged. See the
[printing example](../examples/printing.blood.example) for a constructed
list, a nested type and a structured failure.

### Operation spelling in version 1

An anonymous query with only a selection set uses shorthand. Other
operations keep the keyword, any name, variable declarations and directives
in order. Variable lists attach to a name. An anonymous list has one space
before it, as in `query ($id: ID!) { f(id: $id) }`. Descriptions use quoted
string spelling and one following space. A default uses ` = `. Defaults
and variable declaration directives require constants at every depth.

Aliases, arguments and declarations use `: `. Argument and variable lists
use a comma and one space between entries, with no inner padding. Each
directive has one preceding space. Selections keep their original order
and repetitions, with one space between selections and inside nonempty
braces. A present empty set prints as `{}`. Named spreads use `...Card`.
Inline fragments put one space between `...`, a condition if present,
directives and the set. Successive definitions have one separating space.

The version 1 Profile fixture occupies exactly 111 UTF-8 bytes, excluding
the code fence and its line ending.

```graphql
query Profile($id: ID!, $first: Int!) { user(id: $id) { name label: nickname posts(first: $first) { title } } }
```

### Selecting and printing one operation

```blood
graphql.print.operation(input: graphql.print.Input, selector: graphql.print.Selector,
                        options: graphql.print.Options) -> Result<str, graphql.DocumentReport>
```

| Argument | Meaning |
| --- | --- |
| `.Indexed(index)` | Borrow a checked `DocumentIndex` and reuse its graph |
| `.Detached(root)` | Borrow a `Document` node and check the current syntax and graph |
| `.Named("Profile")` | Select that exact case-sensitive operation name |
| `.Sole` | Require exactly one operation, named or anonymous |

An empty name never selects an anonymous operation. Missing and ambiguous
requests have [separate codes](diagnostics.md#printer-reports). A fragment
and an operation may share a name. The whole input must pass duplicate,
unknown-spread and cycle checks, including unreachable definitions.
Top-level SDL is skipped. No field, type or directive needs to resolve
against a schema.

The result starts with the selected operation. Each reachable fragment
follows once in depth-first order of first use. All spread sites remain in
their original parents, even when repeated or guarded by `@skip(if: true)`.
The [five-site example](#fragments-used-by-one-operation) emits `Card`, `Name`, then `Details`.
File submission order has no effect. Every print starts a fresh spread
budget for reachability. Detached preparation also gets a separate full
spread budget for all definitions. The hard depth ceiling applies during
preparation. Lower print depth and byte limits apply to the emitted syntax.

Keep the index, root and any borrowed selector name alive during the call.
The returned text is independent of them. For persisted operations, hash
the **exact returned UTF-8 bytes** and send those same bytes. Keep the
format version and runtime bindings separate. The printer adds no BOM,
trailing newline, comments or selections. Changing a token, alias or
selection order can change the identifier. The [consumer example](../examples/printing.blood.example)
prints the same text from a two-file index and a span-free document.
