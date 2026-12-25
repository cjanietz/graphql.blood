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

## Schema compilation

Load each named SDL file once with `graphql.load_sources`. Then call
`graphql.schema.compile(move sources, options)`. It returns
`Result<graphql.schema.Schema, graphql.DocumentReport>`. A failure
returns [diagnostics](diagnostics.md#schema-compilation) and no schema.
The loader and ordinary parsing continue to accept mixed documents.
Compilation requires SDL alone. It uses no host capabilities.

`graphql.schema.CompileOptions` applies to one compilation. The first
two allowances default to the maximum unsigned 64-bit count.

| Option | Inclusive allowance |
| --- | --- |
| `max_definitions` | Top-level source definitions, including extensions |
| `max_work` | Source syntax nodes plus semantic comparisons and derived dependencies |
| `max_issues` | Retained errors, default 1. Zero preserves failure and truncation. |

Every source node under the document costs one unit in preorder.
`type Query { id: ID }` fits one definition and six work units. Five
units fail at `ID`. The compiler supplies its own fixed catalog.
For untrusted input bound the number and total bytes of files before
loading, set the loader's per-file [parser limits](#options) and supply
finite compilation limits. Loading and compilation have separate issue
allowances.

### Compilation work

The compiler visits files by exact name and nodes in source order. The
definition allowance is checked before the first work unit on that
definition. After the syntax pass, the following checks each cost one
additional unit, in declaration and composition order.

1. For a directive application, examine each declared argument for
   omission, including arguments supplied explicitly. The site is the
   application. This also applies to the signatures of standard directives.
2. At an input object literal, examine each declared field for omission.
   When an input field default activates another default through an
   omission, record one extra dependency at that literal. Validate each
   declared default once. These checks also apply inside nested constants.
3. For each implementation, test each inherited ancestor at the written
   interface name. Compare each contract field and each of its arguments
   at their declared names. Check each extra argument at its own name.

Applied argument values are checked during the application pass, before
declared defaults. Interface checks come last. Explicit references,
including union members and implemented interfaces, already pay their
syntax cost. Reusing these edges and building an object's singleton set
cost no additional units.

| Complete SDL | Syntax | Extra work | Total | First excess with one less |
| --- | ---: | ---: | ---: | --- |
| `type Query { id: ID @deprecated }` | 8 | 1 argument | 9 | `@deprecated` |
| `directive @d(x: Int y: Int) on OBJECT type Query @d(x: 1) { id: ID }` | 22 | 2 arguments | 24 | `@d(x: 1)` |
| `type Query { id: ID } input X { a: Int b: Int = 0 } input Y { x: X = {} }` | 24 | 2 fields and 1 dependency | 27 | `{}` |
| `interface N { f(x: Int): ID } interface R implements N { f(x: Int): ID } type Query implements R & N { f(x: Int y: Int! = 0): ID }` | 42 | 1 ancestor, 3 fields and 5 arguments | 51 | `y` |

The first excess stops compilation with `SCHEMA_LIMIT`. The ordinary
issue ordering and retention limit still apply. A new call gets fresh
allowances. Sorting, token length and any custom checker work also
affect run time. See the [budget and graph tests](../tests/compiler_stress_tests.blood)
for the same boundaries with reordered files.

### Combining schema files

A type and a directive can share a name. The schema declaration has its
own slot. All names are case-sensitive. Compilation finds the bases first,
so an extension can be in an earlier file. Schema, scalar, object,
interface, union, enum, input object and directive extensions contribute
in exact logical filename and byte order after their base. Each member
keeps its original file. A declaration completed by an extension is
checked after merging.

Without a `schema` declaration the compiler selects existing `Query`,
`Mutation` and `Subscription` types as conventional roots. An explicit
`schema { query: Read }` selects only `Read`, even if `Mutation` exists.
An `extend schema` can add a missing mapping. Each operation has at most
one mapping, the query root is mandatory and assigned roots must be
distinct objects.

### Borrowed schema lookups

A successful `Schema` owns the parsed source trees. Keep it alive while
using `schema.view()` and all borrowed results. The view and declarations
are copyable read-only handles into that owner. Persist exact names or
coordinates across compilations. Repeated lookups reuse the same indexes.

| `SchemaView` call | Result |
| --- | --- |
| `schema()` | The schema declaration, synthetic if implicit |
| `root("query")` | Optional root object for `query`, `mutation` or `subscription` |
| `definition("User")`, `directive("tag")` | Optional type or directive by name, without `@` |
| `field("User", "posts")`, `argument("User", "posts", "first")` | Optional output field or its argument |
| `input_field("Filter", "limit")`, `enum_value("Color", "RED")` | Optional input field or enum value |
| `directive_argument("tag", "value")` | Optional directive argument |
| `types()` | Application types in case-sensitive name order, including unused types and custom scalars |

Missing names and inapplicable member kinds return `None`. A `Declaration`
exposes `name()`, `kind()`, `coordinate()`, `description()`, `origin()` and
`located()`. A missing description differs from an empty string. Use
`extension_count()` and `extension_at(i)` for extension syntax. A merged
declaration’s `members()` lists its fields, arguments, enum values, union
references or written root mappings. `interfaces()` lists implemented
interface references separately. These lists and `types()` offer `len()`
and zero-based `at(i)`. Out-of-range positions return `None`.

`type_ref()` on a typed member returns a `TypeRef`. Inspect `syntax()`,
`text()`, `nullable()` and `element_type()` for ordered wrappers. Follow
`definition()` to the named type and use `is_input()`, `is_output()`,
`is_leaf()` and `is_composite()` there. `default_value()` on a declaration
returns optional located syntax, including explicit null and false.
`required()` applies to input positions and is true for non-null inputs
without a default. See the [two-file example](../examples/compiled_schema.blood.example)
for `User.posts` returning `[Post!]!` and its required `first: Int!`.

### Directive and introspection metadata

Use `view.directives()` for all directive definitions. A declaration has
`repeatable()`, `allows("OBJECT")` and zero-based `location_at(i)` for its
declared locations. Iterate `application_count()` and `application_at(i)`
for the original annotations, including those on extensions.
Each application is a `LocatedNode`. Use `member(.Arguments, "reason")`
to distinguish a supplied argument from an effective default.

- `is_deprecated()` and `deprecation_reason()` distinguish a current
  declaration from an empty reason and the default `No longer supported`.
  For `directive @old @deprecated on OBJECT`, `view.directive("old")`
  returns a deprecated declaration with that default reason.
- `specified_by_url()` exposes the URL on a custom scalar. `is_one_of()`
  identifies a OneOf input. Both reflect the checked declaration.
- `definition` resolves the five standard scalars and all eight
  [September 2026 introspection types](https://spec.graphql.org/September2026/#sec-Schema-Introspection.Schema-Introspection-Schema).
  The five built-in directives are available without declarations. A
  matching explicit definition retains its source. Synthetic metadata has
  no file, excerpt or position. Inspect a synthetic default's `syntax()`.

`field("N", "__typename")` on an interface and `field("U", "__typename")`
on a union both resolve to `String!`. An object also supports this lookup.
With `schema { query: Read }`, only `Read` supplies `__schema: __Schema!`
and `__type(name: String!): __Type`. Implicit fields stay out of `members()`.
Schema lookups describe types. Operation-context restrictions, introspection
execution and server policy belong to the consumer.

### Constants and custom scalars

Compilation checks defaults on field and directive arguments, input
fields and values supplied to SDL directives. It validates each list
item and accepts a single compatible item in a list position. The
original literal survives. `Int` has a signed 32-bit range, `Float` must
be finite and `ID` accepts strings or integer literals independently of the
`Int` range. Enum literals must be unquoted members of their type.

A declared custom scalar needs no code until an input uses a non-null
literal of that type. `CompileOptions.scalar_policy` defaults to `.Strict`.

- `compile(move sources, options)` rejects a custom literal in strict mode.
- `compile_with(move sources, options, checker)` takes a synchronous
  `|str, graphql.Node| -> bool` checker. It borrows the scalar name and
  original literal. Returning false rejects that value. The schema retains
  no checker. See the [Date example](../examples/compiled_schema.blood.example).
- `.Opaque` skips the checker and records every unverified literal.
  Read `view.unchecked_count()` and `view.unchecked_at(i)`. Each result
  exposes `scalar()`, `coordinate()` and `literal()`, including the original
  nested syntax and file. GraphQL null, list and object checks still apply.

Input objects admit recursive values when each required path has a
finite choice. A nullable field or an empty list can terminate ordinary
recursion. OneOf inputs require exactly one non-null selection. Fields
must be nullable without defaults, including fields added by extensions.
An extension cannot add `@oneOf`. The sole choice in `input A @oneOf { next: A }`
can never terminate. Adding `id: ID` supplies a finite alternative.

Default expansion is independent. In `input A { next: A = {} }` the
omitted field reuses its own default. Supplying `{ next: null }` instead
ends expansion. A default of `[{}]` on `children: [A!]` also recurs,
while `[]` terminates.

### Type relationships

Suppose `Resource` implements `Node`, `Post` implements both, `User`
implements `Node` and `union Search = User | Post`. The order of files
and union members has no effect on these results.

| Call | Result |
| --- | --- |
| `view.possible_types("Search")`, `view.possible_types("Node")` | `Post`, `User`, each once in name order |
| `view.possible_types("Post")`, `view.possible_types("Resource")` | `Post` alone |
| `view.is_subtype("Resource", "Node")`, `view.is_subtype("Post", "Search")` | True |
| `view.overlaps("Resource", "Search")` | True since both allow `Post` |
| `view.is_subtype("Resource", "Search")` | False since only objects are union members |
| `view.overlaps("User", "Resource")` | False since the possible objects are disjoint |

`possible_types` returns optional borrowed `Declarations`. A known
interface with no objects has a present empty list and overlaps itself.
Scalars and unknown names have no list and never overlap. A missing
name makes `is_subtype` false even if both strings are identical.

Pass the candidate first and the expected type second. For named types
`is_subtype` accepts equality, explicit interface implementation and
object membership in a union. Use `candidate.is_subtype_of(expected)`
on two `TypeRef` values to include wrappers. `[Post!]!` satisfies `[Node]`
and the reverse fails. Across owners the expected name is resolved in
the candidate's schema. A missing name there returns false. See the
[interface tests](../tests/compiler_interface_tests.blood).
