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

### Printing several operations from one detached root

For a generated document, move the checks outside the loop over operation
names. Call `graphql.print.prepare_detached(root, options)` once, then call
`printer.operation(.Named(name))` on the successful result for each name.
The [printing example](../examples/printing.blood.example) builds two queries
without source text. For a single print, keep using `.Detached(root)`.
An `.Indexed(index)` input already reuses its graph.

```blood
graphql.print.prepare_detached(root: view graphql.Node, options: graphql.print.Options)
    -> Result<graphql.print.PreparedDocument, graphql.DocumentReport>
printer.operation(selector: graphql.print.Selector) -> Result<str, graphql.DocumentReport>
```

Preparation performs the same whole-document syntax and graph checks as
`.Detached`. The printer owns the graph, copies the options and borrows the
root. Keep the root alive and unchanged through the last call. Prepare
again after editing the tree or to change limits.

Each `.Sole` or `.Named` selection starts with fresh limits and returns
owned text or a report with synthetic origins. A missing name, ambiguous
selection or output limit failure leaves the printer ready for another call.

## Schema compilation

Load each named SDL file once with `graphql.load_sources`. Then call
`graphql.schema.compile(move sources, options)`. It returns
`Result<graphql.schema.Schema, graphql.DocumentReport>`. A failure
returns [diagnostics](diagnostics.md#schema-compilation) and no schema.
The loader and ordinary parsing continue to accept mixed documents.
`compile` accepts only SDL and uses no host capabilities. For a saved
JSON response, [load an introspection result](#importing-a-saved-introspection-result)
to obtain the same schema and lookup API.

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

## Operation validation

```blood
graphql.validate.document(schema.view(), .Indexed(index), graphql.validate.Options {})
graphql.validate.document(schema.view(), .Detached(tree.root), graphql.validate.Options {})
```

Both forms return `Result<graphql.validate.ValidatedDocument, graphql.DocumentReport>`.
Keep the schema and the index or detached root alive while reading the success
result. Its `operation_count()` includes every operation. A failure owns its
[report](diagnostics.md#operation-validation), even after the inputs go away.
See the [independent consumer](../examples/validation.blood.example).

Use an index to preserve filenames and excerpts and reuse a checked graph.
Use a detached `Document` node for edited or constructed syntax. The call checks
the current tree, including constant positions and combined nesting through
64, and treats all executable sites as synthetic. It neither changes the tree
nor emits any bytes. Parsing and printing remain usable independently.

`graphql.validate.Options` provides inclusive `max_work`, `max_spreads` and
`max_field_pairs` allowances. All three default to the maximum unsigned 64-bit
value. `max_issues` defaults to one. All allowances reset per call. Set finite
values for untrusted documents and bound file count and bytes before loading.
Each executable syntax node below the document costs one unit in preorder.
For `{ id }` on `type Query { id: ID }` the operation, selection set, field
and name cost four units. Three units fail at the name.

### Document and graph checks

Check a complete collection before choosing an operation. Validation requires
an operation, permits a single anonymous operation and resolves each operation
kind against its configured schema root. A fragment must be reachable from an
operation. Directives never prune these static checks. Mixed SDL is accepted
by source loading and indexing but rejected by operation validation.

Indexing checks duplicate names, unknown spreads and cycles first. A detached
input gets a fresh `max_spreads` allowance for constructing the same graph.
Both forms then share one semantic allowance across all operations, with fresh
visited fragments for each operation. In `query A { ...F } query B { ...F }
fragment F on Query { ...G } fragment G on Query { id }` the graph has three
written sites and semantic reachability visits four. An allowance of three
fails at the second visit to `G`. Calling `op.reachable` separately still
starts a fresh allowance.

### Selection lookup

Resolve fields on the declared parent type, using the name after the alias.
For `interface Node { id: ID }` and `type User implements Node { id: ID name: String }`,
a field returning `Node` can select `id ... on User { label: name }`. Selecting
`name` directly on `Node` fails. A union permits direct `__typename`. The two
introspection fields `__type` and `__schema` belong to the actual query root.

After unwrapping lists and non-null types, each composite field needs a
selection set. A present empty set counts, so `users {}` is legal for
`users: [User!]!`. A scalar or enum field forbids even an empty set.
Each named or inline spread must be possible in its enclosing type. A
conditionless inline fragment inherits that type. Two abstract types can
overlap through one concrete object even without a subtype relationship.
A validated result preserves the original occurrences, including separate
conditions on repeated selections.

### Arguments, directives and input values

Check each field and directive's arguments independently. Omitting a nullable
or defaulted argument is legal. An explicit `null` still has to satisfy the
type. Every schema argument or input field examined for omission costs one
additional work unit, even when supplied. For `f(x: Int! = 0 y: Boolean! = false)`,
`{ f }` therefore costs six units.

Directives must exist, allow their exact site and permit repetition when
repeated. This includes all operation kinds, variable definitions, fields
and all three fragment locations. A variable definition only accepts constant
directive arguments. Repeatable directives retain their order. A literal
`@skip(if: true)` leaves all static checks in force.

A literal can supply a singleton at each list level. For `[[String!]!]!`,
`"news"`, `[]` and `[["news"]]` pass. `[null]` and `[[null]]` fail.
Input object keys are unique and declared. For `@oneOf` supply exactly one
known field with a non-null value. Built-in scalars and enums use the same
literal checks as schema compilation, preserving syntax and spelling.

`graphql.validate.document_with(schema.view(), input, options, checker)`
takes a synchronous `|str, graphql.Node| -> bool` checker. Under the default
`.Strict` policy each non-null custom literal needs an accepting checker for
this call. A nullable null and a variable reference need none. The result
does not retain the checker. Use `scalar_policy: .Opaque` to leave conversion
to the application while still checking wrappers and enclosing input objects.

Two read-only lists preserve syntax order, including a single entry for a
use in a fragment shared by several operations. Neither consumes issue slots.

- `deprecated_uses()` records the name or enum literal as `at`. Read
  `declaration.coordinate()`, `declaration.deprecation_reason()` and
  `declaration.origin()` for the schema details.
- `unchecked_literals()` records `at`, `scalar` and an optional enclosing
  `declaration` for opaque literals. A variable default can identify its
  `variable` definition without a schema argument coordinate. Read the
  original syntax through `at.syntax()`, including for a detached use.

### Variable positions

Names are case-sensitive within an operation. Check every declared type as
an input type and every constant default against the full declared type.
Each operation joins its own uses and the uses in each reachable fragment
once, at one additional work unit per use. An occurrence only in a directive
counts, even on a skipped path. An unreachable fragment cannot use up an
operation's declarations.

A variable must match the named type and every list level. It can be stricter
about nulls. A nullable variable at a non-null position needs a non-null
variable default or a default on that exact input position. The exception
only applies at the outermost wrapper of the occurrence.

| Variable | Position | Result |
| --- | --- | --- |
| `[ID!]!` or `[ID!]` | `[ID!]` | Pass |
| `ID!`, `[ID]`, `[String!]` or `[[ID!]!]` | `[ID!]` | Fail |
| `Int = 0` | `first: Int!` | Pass |
| `Int` or `Int = null` | `first: Int!` | Fail |
| `Int` or `Int = null` | `first: Int! = 10` on a field, directive or input object | Pass |
| `ID` | Item in `ids: [ID!]! = []` | Fail |
| `[ID] = []` | `ids: [ID!]!` | Fail |
| `Boolean!` | `@include(if: $show)` | Pass |

A direct OneOf member acts as a non-null position. For `id: ID`, `ID!` and
`ID = "fallback"` pass. `ID`, `ID = null` and `String = "fallback"` fail.
The non-null default follows the September 2026 formal variable position
algorithm and differs from GraphQL.js 17.1.0. A variable supplying the
entire object follows its enclosing argument. Runtime values, including
an explicit null supplied for a variable, remain the executor's responsibility.

### Field merging

Each selection set groups fields by response key through named and inline
fragments, including conditional occurrences. Separate operations have
independent roots. For example, `{ viewer { name } viewer { other } }`
retains both child sets. With distinct string fields `name` and `other`,
`{ viewer { label: name } viewer { label: other } }` fails at the two aliases.

Every pair sharing a key needs matching list and non-null wrappers, equal
leaf types or compatible composite children. Distinct concrete parents may
select different fields and arguments. The shape check still applies to
their descendants. On a union, `... on Dog { sound: bark }` and
`... on Cat { sound: meow }` can share a key when both return `String`.
Changing either result to `String!` conflicts. Equal parents and abstract
parents also require the same field name and equivalent arguments.

Argument and input object keys compare in any order. Lists compare in order,
variables by name, and numeric tokens by kind and spelling. Omission differs
from an explicit default. Strings compare by decoded text, including block
strings. This preserves acceptance after version 1 printing normalizes
strings. GraphQL.js 17.1.0 distinguishes quoted and block notation here.
The [merge tests](../tests/validation_merge_tests.blood) check printed
argument order and validate the printed operations again.

`max_field_pairs` pays for each distinct site pair in its comparison context.
The weaker cross-branch shape check cannot replace a full comparison.
`max_work` pays for each inherited edge and field entry, cross-set key
probe, pair candidate (including cache hits), and argument or value node
revisited during equality. `{ id id id }` costs eight syntax units, three
candidate units and three pairs. `{ a: id b: id c: id }` needs no pairs.

### Subscription roots

A subscription needs exactly one root response key. Follow applicable named
and inline fragments against the actual subscription object. Count compatible
repeats once. For `updates: Event`, `subscription { updates { id } updates { name } }`
passes. Adding `other: updates { id }` introduces a second key. Ordinary queries
and mutations may select multiple root keys.

The underlying field cannot be introspection, so `type: __typename` fails
while `__typename: updates { id }` passes. Every root selection, including a
repeat of a spread, must be free of `@skip` and `@include`, even with constant
conditions. The restriction ends at the field. For example,
`subscription { updates { id @include(if: true) } }` passes. Each extra root
selection visit costs one work unit. A subscription selecting a single
argument-free scalar without an alias therefore costs five. These checks
require no event source or transport.

### Choosing validation limits

For a starting point on untrusted inputs, cap source count and total bytes
before parsing, set finite parser token and depth limits, bound indexing,
and pass explicit validation allowances. For example, a service could start
with the following and tune them against its accepted operations.

```blood
graphql.validate.Options {
    max_work: 50000, max_spreads: 1000, max_field_pairs: 5000, max_issues: 10
}
```

Every uncached step through possible types costs one additional work unit.
Each allowance stops at its first excess. Issue capacity only limits retention.
Token length and time spent in the caller's scalar checker need separate
bounds. A caller printing an operation also sets its own byte budget.

These [finite fixtures](../tests/validation_limits_tests.blood) run with
both input forms. The named operation in each graph spreads `F0` once.

| Document | Syntax units | Extra work | Total work | Spread visits |
| --- | ---: | ---: | ---: | ---: |
| 1,000 linked fragments ending in `id` | 7,005 | 2,000 | 9,005 | 1,000 |
| Same chain ending in an empty set | 7,003 | 1,000 | 8,003 | 1,000 |
| 64 diamonds, 193 fragments, one final `id` | 1,484 | 514 | 1,998 | 257 |

Each inherited edge costs one unit even with an empty target. In the
diamonds each edge also visits one inherited field before deduplication.
The 64 equal aliases fixture needs 194 syntax units and 2,016 candidate
units, plus 2,016 pairs. In contrast, 1,024 distinct aliases need 3,074
work units and zero pairs. The parser depth limit stays at 64.

## Operation analysis

Validate the whole collection once with `graphql.validate.document` or
`document_with`. Use the successful document for any number of independent
analysis calls. A document with an invalid sibling has no successful result.

```text
graphql.analyze.operation_at(doc, i) -> Option<OperationHeader>
graphql.analyze.operation(doc, selector, options)
    -> Result<OperationPlan, graphql.DocumentReport>
```

Enumerate from zero to `doc.operation_count()` exclusive. Indexed headers
follow logical filename then definition order. Detached headers follow the
document's definition order. A header provides `name()` (absent for an
anonymous operation), `kind()`, the located `definition()` and the mapped
schema `root()`. An out-of-range index returns `None`.

Use the printer's `.Sole` for exactly one operation or `.Named("Find")` for
a case-sensitive operation name. Empty text never selects an anonymous
operation. Selection precedes all traversal limits. See the [failure
codes](diagnostics.md#analysis-issues).

Keep the validated document, schema and original index or detached root
alive while using the plan. Result views borrow the plan. The selector,
options and literal checker can go away. Use the methods on these views.
Internal rows and offsets have no compatibility guarantee.

The [external example](../examples/analysis.blood.example) selects `Find`
and `Other` from one document and reads `first.header()` after a failed
lookup. Planning leaves syntax, validation facts and version 1 printing
intact. No variable values or host grants are required.

### Dependencies of one operation

Consider two source files named `ops` and `lib`.

```graphql
# ops
query Profile($show: Boolean!) { ...Card ...Details @skip(if: true) ...Card }
query Extra { ...Other }

# lib
fragment Name on Query { id @include(if: $show) }
fragment Card on Query { ...Name }
fragment Other on Query { id }
fragment Details on Query { ...Name }
```

For `Profile`, `plan.dependencies().fragments()` yields `Card`, `Name`,
`Details` once each. `spreads()` yields five sites with targets `Card`,
`Name`, `Details`, `Name`, `Card`. Each has a located `source` definition,
`selection` and `target` definition. The statically skipped fragment is
still a dependency. Only `Extra` uses `Other`. Both file orders give the
[same result](../tests/analysis_dependencies_tests.blood).

`plan.variables()` follows declaration order. `named("show")` finds a
required Boolean in `ops`. Its `use_count()` is one, with `use_at(0)`
pointing to the use in `lib` at `@include(if:)`. Inspect the variable's
`definition()` for directives, `type_ref()` for wrappers, and `default_value()`
for written defaults, including false and null. Each use exposes `variable()`,
`site()`, `declaration()`, `expected_type()`, `default_value()` and
`one_of_member()`. A list item has its own expected type and no enclosing
default. Nested syntax inside an opaque scalar can lack a declared position.

`plan.dependencies().references()` indexes resolved schema declarations
by exact coordinate. Use `named("Query.id")`, then `declaration()`,
`use_count()` and `use_at(i)` to trace each link. The use's `at` is the
original syntax. Its `kind` is `Written` for direct references,
`Signature` for the named types in their signatures, `Concrete` for
derived object and field declarations or `ConcreteSignature` for
a narrower return type. Omitted arguments stay absent from the source.
For example, find a declared default with
`schema.view().argument("Query", "search", "limit")` and the returned
declaration's `default_value()`. The fragment, spread, variable and reference
collections provide `len()` and zero-based `at(i)`, returning `None` out of range.

Use `deprecated_count()`, `deprecated_at(i)`, `unchecked_count()` and
`unchecked_at(i)` on the dependencies for validation observations in
validation order. A shared use appears once in each reaching operation.
Read the use and declaration through their own located nodes even when
both files have the same logical name.

### Reading a response shape

Start at `plan.result()`. Each `SelectionShape` has a named `definition()`
and concrete branches accessible with `len()`, `at(i)` and `branch(name)`.
A `TypeBranch` has an `object()` declaration and ordered fields. Look up
a response key with `field(key)` or enumerate it with `at(i)` and `len()`.
Keep the plan live while reading these views.

In the [Profile example](../examples/analysis.blood.example), select
`branch("Query")` and `field("user")`, then follow `children()` to
`branch("User")`. The keys there are `name`, `label` and `posts` in order.

| Field method | Result on `label` | Result on `posts` |
| --- | --- | --- |
| `key()` | `label` | `posts` |
| `name()` | `nickname` | `posts` |
| `declaration().coordinate()` | `User.nickname` | `User.posts` |
| `type_ref().text()` | `String` | `[Post!]!` |
| `children()` | Absent | Shape with the `Post.title` field |

List nesting and item nullability are on the type reference. The child
shape describes the object inside those wrappers. An empty composite
selection has a child shape even when no fields are selected. Only selected
relationships are followed, so a recursive schema yields a finite plan.

For source tracing use `occurrence_count()` and `occurrence_at(i)` on a
field or branch to enumerate field sites in encounter order. Each
occurrence gives access to the original `site()`,
including argument and directive syntax, the declared `parent()` and
`declaration()`, its `container()` and its result `field()` or `fragment()`.
Walk a branch from `root_at(i)` for each of its `root_count()` contributing
sets. Each set has ordered `at(i)` entries for fields, inline fragments
and named spreads, and links back through
`incoming_at(i)` and `incoming_count()`. Repeated spreads share the same
target set and retain separate incoming links.

### Presence and field order

`field.presence()` describes selection within an existing, non-null object.
Check `field.type_ref()` separately for the value's nullability.

| Query selections | Presence of the child on a returned viewer |
| --- | --- |
| `viewer @include(if: $show) { id }` | `id` is `Always` |
| `viewer { id } viewer @include(if: $show) { label: nickname }` | `id` is `Always` and `label` is `Conditional` on `show` |
| `viewer { id @include(if: $x) @skip(if: $x) }` | `id` is `Never` even if its type is `ID!` |

In the middle row a missing key when false differs from a selected null
nickname when true. The same rules apply to non-null list items. An
excluded key retains its syntax and dependencies. A custom directive is
available on the occurrence without any assumed inclusion behavior.

`Conditional` carries a symbolic `Condition`. `kind()` gives `True`, `False`,
`Variable`, `Not`, `And` or `Or`. Use `variable()` to find the declaration
and its default, and `operand_count()` with `operand_at(i)` to read operands.
A default can be overridden. Analysis never substitutes runtime values.
Constants, direct complements and identical expressions fold locally.
Equivalent expressions need not have identical syntax. See the [small
test interpreter](../tests/analysis_evaluator_tests.blood) for examples.

`field.guard()` and `occurrence.guard()` include the path to the parent.
`occurrence.local_condition()` covers only that site's directives.
Static enumeration uses first syntactic encounter in each applicable
branch. For `a: save @include(if: $early) b: erase a: save`, both keys
are always selected. Their first active order is `a, b` when true and
`b, a` when false. Inspect the original ordered sets and guarded edges
for execution-sensitive uses. In particular, a skipped spread does not
consume the later active use of the same fragment. The plan leaves
[printing](#executable-printing) and execution order to their callers.

### Concrete branches and discriminators

Objects have a single branch. Interfaces and unions have one per known
concrete object in name order. A branch can have no fields, and an
interface without implementing objects has no branches. Type conditions
narrow the applicable objects at each enclosing fragment. Within a branch
the field's declaration and type are those of the concrete object. For
example, `Post.id: ID!` may refine `Node.id: ID`. The occurrence still
exposes the written selection against `Node`. Keep child shapes attached
to their branch, even for equal response keys and return type names.

For an abstract shape, inspect `discriminator_count()` and
`discriminator_at(i)` in first-branch encounter order. Each entry gives the
response `key` of an unconditional `__typename` and its `coverage`.
The [union example](../examples/analysis.blood.example) checks three
variations on `Pet`, with `sound` resolving to `Dog.bark` or `Cat.meow` in
the branches that select it.

- `kind: __typename` on `Pet` has `Unrestricted` coverage.
- The same alias inside separate fragments on every known object has
  `KnownTypes` coverage. Adding another object can invalidate that choice.
- Without a shared guaranteed meta-field, the list is empty. A conditional
  key, different aliases or an ordinary field aliased to `__typename`
  cannot establish a discriminator on their own.

A client that needs a type tag chooses how to handle missing coverage.
If it changes the document, validate and analyze the new syntax and print
that same document for transport or persisted queries. Analysis never
inserts a field or rewrites an alias.

### Choosing analysis limits

Each request starts with fresh inclusive `graphql.analyze.Options`.
By default the three traversal and storage limits are the maximum
`u64` and `max_issues` is one. For untrusted inputs, cap loading, indexing,
compilation and validation separately. Set finite analysis limits suited to
the operations you accept. The [consumer](../examples/analysis.blood.example)
uses the following settings.

```blood
graphql.analyze.Options {
    max_spreads: 100, max_work: 10000, max_records: 10000, max_issues: 1
}
```

Selection runs first. The operation header is followed by the spread
walk, observations, variables and written schema references. Projection
then builds branches and groups, resolves concrete references and combines
conditions. Each step checks work before its corresponding record growth.
A named spread checks its own allowance before retaining the edge.

| Allowance | What uses one unit |
| --- | --- |
| `max_spreads` | Each spread in the operation or a reachable definition. Visit each definition once in first-use order. A repeated edge still counts. |
| `max_work` for dependencies | Each visited definition, variable declaration or use, tooling observation and typed reference, including arguments, directives and signature types. Derived reference lookups count even when already seen. |
| `max_work` for a shape | Each candidate object, contextual set, outgoing selection, applicable field contribution, type test, directive inspected for inclusion, join input revisited, operand inspected during composition, coverage check and discriminator candidate checked on a branch. |
| `max_records` for dependencies | Each header, fragment, spread, observation, variable declaration or use, distinct schema declaration and link to a use. |
| `max_records` for a shape | Each branch, grouped field, field occurrence, contextual fragment edge, extra child link, discriminator, expression node and operand link. The owning field or header includes the shape. A field occurrence includes its first child link. Boolean constants are inline. |
| `max_issues` | One retained issue per failure. The call stops on the first failure even with zero capacity. |

These are logical counts, independent of allocator capacity. For
`{ id }` on `type Query { id: ID }`, zero spreads, eight work units and ten
records suffice. Work covers a definition, three references, one object,
one set, one selection and one contribution. The header, three declarations,
three use links, branch, group and occurrence take ten records. See the
[boundary tests](../tests/analysis_limits_tests.blood) and the [shared graph
tests](../tests/analysis_stress_tests.blood) for larger examples. Each
[failed request](diagnostics.md#analysis-issues) can be retried on the same
validated document.

## Importing a saved introspection result

Use `graphql.introspection.load(input, options)` for a single
`graphql.SourceInput`. The caller supplies a nonempty logical name and the
UTF-8 response text in memory. Loading never opens the name as a path or
URL. The result is an owning `graphql.schema.Schema` or an owned
`graphql.DocumentReport`. A partial response cannot produce a schema.

The [standalone example](../examples/introspection.blood.example) uses
these signatures with an empty dependency grant.

```blood
graphql.introspection.load(input: graphql.SourceInput, options: graphql.introspection.Options)
    -> Result<graphql.schema.Schema, graphql.DocumentReport>
graphql.introspection.load_with(input: graphql.SourceInput, options: graphql.introspection.Options,
                                checker: |str, graphql.Node| -> bool)
    -> Result<graphql.schema.Schema, graphql.DocumentReport>
```

Both calls borrow the input and options during the call. The schema or
report owns its retained text. Keep the schema alive while borrowing a view,
declaration or import information. A strict scalar checker receives the
scalar name and each applicable non-null literal synchronously. The loader
retains neither the closure nor its captures. Plain `load` rejects unchecked
custom literals. With `compile.scalar_policy` set to `.Opaque`, either loader
records them for `view.unchecked_at(i)` and skips the callback. Snapshot
compatibility does not change scalar policy.

Here is a minimal input. The one line takes 255 UTF-8 bytes without a
trailing newline.

```json
{"__schema":{"queryType":{"name":"Query"},"mutationType":null,"subscriptionType":null,"types":[{"kind":"OBJECT","name":"Query","interfaces":[],"fields":[{"name":"id","args":[],"type":{"kind":"SCALAR","name":"ID"},"isDeprecated":false}]}],"directives":[]}}
```

The same content also works as the `data` property of a response.

```json
{"extensions":{},"data":{"__schema":{"queryType":{"name":"Query"},"mutationType":null,"subscriptionType":null,"types":[{"kind":"OBJECT","name":"Query","interfaces":[],"fields":[{"name":"id","args":[],"type":{"kind":"SCALAR","name":"ID"},"isDeprecated":false}]}],"directives":[]}},"errors":[]}
```

Both resolve `Query.id` to `ID`. The query root name is at
`/__schema/queryType/name` in the first example and
`/data/__schema/queryType/name` in the second. Provide all three root
properties, using JSON null for an unsupported operation. Supply arrays for
`types` and `directives` even when empty. An inner schema object by itself
has no envelope. Object property order is immaterial. All properties,
including ignored extensions, must be valid JSON with unique decoded keys.
See [import diagnostics](diagnostics.md#introspection-import).

### Snapshot roots and order

Root mappings are explicit. If `queryType` is `{"name":"Read"}` and
`mutationType` is null, only `Read` supplies query meta-fields. An object
named `Mutation` remains an ordinary application type. The ordered
`schema.view().types()` list includes that object and unused custom scalars.
It excludes standard scalars and introspection types. Members, arguments,
implemented interfaces, union references, enum values and directive
locations keep their array order. A query with declared fields `second`
then `first` exposes those two members in that order, even after reordering
the type definitions. Implicit fields remain accessible through lookup.

### Snapshot types and defaults

Select `kind` and `name` at each type reference and enough nested
`ofType` links to reach the named type. A chain of `NON_NULL`, `LIST`,
`NON_NULL`, `OBJECT Post` resolves to `[Post!]!`. A list contributes one
level to `max_type_depth`. A non-null wrapper contributes none. The JSON
container depth still counts both wrappers.

Every input field, field argument and directive argument needs a
`defaultValue` property. A non-null value is a JSON string containing
one GraphQL constant.

| Input | JSON value | Result | Required |
| --- | --- | --- | --- |
| `a: Int` | `null` | No default | No |
| `b: Int` | `"null"` | Null literal | No |
| `c: Boolean!` | `"false"` | Boolean false | No |
| `d: String` | `"\"null\""` | String containing the word null | No |
| `e: Boolean!` | `null` | No default | Yes |

Read the constant through `declaration.default_value()`. A nested value's
`syntax()` gives its own kind and value. Its `original()` recovers the
entire quoted JSON token so that escapes cannot misplace the excerpt.

### Producing a complete snapshot

When exporting with the [pinned GraphQL.js query builder](https://github.com/graphql/graphql-js/blob/a58e1fb9c38e3483ee7ac9380e11cd1715ebe5e6/src/utilities/getIntrospectionQuery.ts),
use the following options on a server that supports them. Run the query in
the producer and save the complete response. Blood only consumes the text.

```js
import { getIntrospectionQuery } from "graphql"
const query = getIntrospectionQuery({
  descriptions: true,
  schemaDescription: true,
  specifiedByUrl: true,
  directiveIsRepeatable: true,
  inputValueDeprecation: true,
  experimentalDirectiveDeprecation: true,
  oneOf: true,
  typeDepth: 16,
})
```

Check for `includeDeprecated: true` at **six** sites. They are
`__Schema.directives`, `__Type.fields`, `__Type.enumValues`,
`__Type.inputFields`, `__Field.args` and `__Directive.args`. Request
`isOneOf`, `isRepeatable` and deprecation state and reasons. A producer can
otherwise hide an entire argument. Even a strict load cannot detect such a
filter. Control the export if completeness matters.

Each list and each non-null wrapper needs an `ofType` link. Five lists with
non-null items can need ten links. The builder's default nine would stop
early. If `INTROSPECTION_TRUNCATED_TYPE` occurs, increase `typeDepth` to
cover the deepest chain and regenerate the snapshot. Choose a depth appropriate for the schema.

### Snapshot fidelity

`graphql.introspection.Options {}` uses `.Strict`. Choose
`Options { mode: .Compatible }` explicitly for older responses.

| Property or condition | Strict | Compatible |
| --- | --- | --- |
| Missing `isOneOf` on an input object, `isRepeatable` on a directive or `isDeprecated` on a field, argument or input field | `INTROSPECTION_MISSING_FEATURE` | Use false and record one `AssumedFalse` notice per omission |
| Explicit Boolean at those positions | Use the reported value | Same |
| Null or wrong kind for a Boolean, reason without reported deprecation, missing structure or invalid schema | Fail | Fail |
| Missing description, reason, scalar URL, enum member or directive deprecation flag | Retain omitted coverage | Same |
| Extra `FRAGMENT_VARIABLE_DEFINITION` value on `__DirectiveLocation` | Record `UnsupportedLocation` and exclude it from lookup | Same |
| A directive using that location | Fail | Fail |
| Exact older server signatures below | `BUILTIN_CONFLICT` | Report each `CatalogNormalization` and use the local signature |
| Other conflicting or duplicate built-ins | Fail | Fail |

The [older fixture](../tests/import_catalog_tests.blood) has a nullable
`@deprecated(reason: String = "No longer supported")` with no
`DIRECTIVE_DEFINITION` location, no filter on `__Schema.directives`,
nullable `Boolean = false` on the other five filters and no
`__Directive.isDeprecated` or `__Directive.deprecationReason`. Each supplied
definition must match a complete accepted shape, including defaults. Local
lookups retain the non-null defaulted reason, six non-null defaulted filters
and both deprecation fields. These lookups describe the local catalog.
They cannot establish which introspection queries a remote server supports.

`view.import_info()` borrows the snapshot's `name`, `mode` and ordered
notices. Iterate `notice_count()` and `notice_at(i)` for `kind`, `property`,
`coordinate`, `path` and `effective`. Inspect the producer's original
catalog records through `catalog_count()`, `catalog_at(i)` and
`view.reported_catalog_at(i)`. The last returns a located node whose
`original()` recovers the JSON record, including any older signature.
Out-of-range access returns absence. SDL views have no import information.

`declaration.json_path()` points into the actual envelope. Ask
`declaration.coverage("description")` or use the property names
`specifiedByURL`, `isOneOf`, `isRepeatable`, `isDeprecated`,
`deprecationReason` and `defaultValue`. Applicable properties distinguish
`.Reported` (including an empty string or false), `.Null`, `.Omitted` and
`.Assumed`. Inapplicable properties, SDL and synthetic declarations return
absence. A deprecated member can have no reported reason.

`applications_available()`, `extensions_available()`,
`sdl_locations_available()` and `deprecated_inclusion_verified()` all
return false on import information. A merged type still exposes its fields.
An empty application or extension list provides no history of the original
SDL. Catalog entries supplied only by the compiler have synthetic origins.

### Choosing import limits

Set each allowance for the inputs you accept. The defaults trust the caller
for byte and value counts and use a maximum of 128 open JSON containers and
64 list levels. `constants` inherits the parser defaults. `compile` inherits
the compiler defaults, including one retained issue. Here is a finite
example for an application with a known export size.

```blood
let options = graphql.introspection.Options {
    max_bytes: 8388608, max_json_values: 500000, max_json_depth: 96, max_type_depth: 32,
    constants: graphql.Options { max_bytes: 65536, max_tokens: 8192, max_comments: 64, max_depth: 32 },
    compile: graphql.schema.CompileOptions { max_definitions: 10000, max_work: 2000000, max_issues: 20 }
}
```

1. Check the name and total UTF-8 bytes before decoding. Count each JSON
   value, including the root and ignored subtrees, in textual preorder.
   Count empty objects and arrays as containers. Keys take no value units.
   The JSON depth ceiling is 128 even with a larger requested limit.
2. Check the envelope, records and references. Each reference has a fresh
   list-depth budget capped at 64. Each default has fresh byte, token,
   comment and depth limits applied to decoded GraphQL text. The importer
   supplies the name and location handling. The parser ceiling is 64.
3. Charge normalized syntax under `compile`. Count the explicit schema,
   then application types and custom directives in their array order.
   Check the definition allowance before charging that definition's nodes,
   including names, descriptions, wrappers and constants. Supplied catalog
   records count toward the JSON limits. Catalog nodes cost no compiler
   units. Defaults, omissions, dependency edges and interface comparisons
   use the remaining shared [compiler budget](#schema-compilation).
4. Retain up to `max_issues` across the load. A zero allowance still returns
   a failed report on error. Retry with a fresh budget. Scalar checker work
   belongs to the caller.

The [minimal snapshot](#importing-a-saved-introspection-result) needs 20
JSON values, seven containers, two definitions and ten compiler work units.
The schema mapping takes four units and the query object takes six. See
[boundary diagnostics](diagnostics.md#snapshot-limit-examples) and the
[aggregate tests](../tests/import_limits_tests.blood).
