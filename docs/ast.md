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
