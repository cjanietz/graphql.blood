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
