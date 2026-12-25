# Reading a parse tree

Tree owns the source string and root Node. Keep it alive while reading its
children and original text. Its token_count records significant tokens.
A document root has Kind.Document and Role.Root. Standalone parsers return
the parsed construct as the root.

Kind identifies syntax and Role identifies the child's purpose in its parent.
For example, find an OperationDefinition under Definitions, its SelectionSet
and then a Field under Selections. A Name may represent an Alias or the
field's Name. Match both properties before assuming a child has a particular
meaning. Children preserve source order and optional children can be absent.

Node.value carries text such as a decoded string or an exact numeric lexeme.
The block flag distinguishes block strings and repeatable describes directive
definitions. A Span is a half-open range of zero-based UTF-8 byte offsets.
Tree.original(node) returns the source slice for a valid span or None for
missing or invalid ranges. Use nodes from the same tree because offsets alone
cannot identify a foreign source. Disabling locations preserves the structure
and values while omitting spans.

## Reading by role

Use `graphql.ast.member(set, .Selections, "nickname")` for the selection
`label: nickname`. On that field, `graphql.ast.name(field)` borrows
`nickname`, and `graphql.ast.response_key(field)` borrows `label`. A plain
field uses its name for both. A spread has no response key. A direct
`child(field, .Description)` can be present even when its value is empty.
All these views refer to the original children. Keep the parent alive until
the last use. The [API reference](api.md#borrowed-syntax-access) lists the signatures.

## Reading a declaration

`graphql.ast.type_ref(users)` returns the outer type on a declaration, or
the input itself for a type reference. Follow `child(wrapper, .Type)` to
inspect each successive wrapper. For `users: [[User!] ]!`, `type_text(users)`
returns the owned string `[[User!]]!` and `named_type(users)` borrows `User`.
The outer reference is non-null. `element_type(users)` returns the nullable
`[User!]` and its own element is non-null `User!`. A non-list has no element.

On variable, argument and input field definitions, `default_value` borrows
the literal node, including an explicit `null` or `false`. `required` is true
only for a non-null outer type with no default. Other kinds have no
requiredness. These are structural checks and do not resolve type names.
