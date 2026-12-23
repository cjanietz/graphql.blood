// Reviewed witnesses for September 2026 Appendix C. Groups share witnesses
// where one input exercises several nested productions.
export const witnesses = new Map();
function cover(names, ...tests) {
  for (const name of names.split(" ")) {
    if (witnesses.has(name)) throw Error("duplicate production " + name);
    witnesses.set(
      name,
      tests.map((t) => "graphql." + t),
    );
  }
}
cover(
  "SourceCharacter Whitespace LineTerminator Comment CommentChar Comma Ignored UnicodeBOM",
  "ref_001_1",
  "ref_003_1",
  "ref_021_1",
  "inclusive lexer limits",
  "ref_045_1",
);
cover(
  "Token Punctuator Name NameStart NameContinue Letter Digit",
  "ref_018_1",
  "ref_045_1",
  "ref_087_1",
  "ref_015_1",
);
cover(
  "StringValue StringCharacter EscapedUnicode HexDigit EscapedCharacter",
  "ref_010_5",
  "ref_010_9",
  "ref_010_11",
  "ref_010_15",
);
cover(
  "BlockString BlockStringCharacter",
  "ref_012_5",
  "ref_012_7",
  "ref_012_11",
);
cover(
  "IntValue IntegerPart NegativeSign NonZeroDigit FloatValue FractionalPart ExponentPart ExponentIndicator Sign",
  "ref_015_3",
  "ref_015_5",
  "ref_015_7",
  "ref_015_8",
  "ref_015_14",
  "ref_015_15",
);
cover(
  "Value BooleanValue NullValue EnumValue ListValue ObjectValue ObjectField",
  "all literal forms",
  "ref_038_1",
  "ref_072_1",
);
cover(
  "Type NamedType ListType NonNullType",
  "ref_075_1",
  "ref_077_1",
  "ref_078_1",
  "ref_079_1",
);
cover(
  "Document Definition ExecutableDocument ExecutableDefinition OperationDefinition OperationType",
  "ref_045_1",
  "ref_047_1",
  "ref_048_1",
  "mixed schema and executable",
);
cover(
  "Description Variable VariablesDefinition VariableDefinition DefaultValue Argument Arguments Directives Directive",
  "ref_045_1",
  "ref_094_1",
  "ref_124_1",
);
cover(
  "SelectionSet Selection Field Alias FragmentSpread FragmentDefinition FragmentName InlineFragment TypeCondition",
  "ref_045_1",
  "ref_059_1",
  "ref_061_1",
);
cover(
  "SchemaCoordinate SchemaCoordinateToken SchemaCoordinatePunctuator TypeCoordinate MemberCoordinate ArgumentCoordinate DirectiveCoordinate DirectiveArgumentCoordinate",
  "coordinate examples",
  "ref_080_1",
  "ref_081_1",
  "ref_083_1",
  "ref_085_1",
  "ref_086_1",
);
cover(
  "TypeSystemDocument TypeSystemDefinition TypeSystemDefinitionOrExtension SchemaDefinition RootOperationTypeDefinition TypeDefinition",
  "ref_099_1",
  "ref_141_1",
);
cover(
  "TypeSystemExtensionDocument TypeSystemExtension TypeExtension SchemaExtension ScalarTypeExtension ObjectTypeExtension InterfaceTypeExtension UnionTypeExtension EnumTypeExtension InputObjectTypeExtension DirectiveExtension",
  "extension content",
  "ref_109_1",
  "ref_140_1",
  "ref_141_1",
);
cover(
  "ObjectTypeDefinition ImplementsInterfaces FieldsDefinition FieldDefinition ArgumentsDefinition InputValueDefinition InterfaceTypeDefinition",
  "ref_096_1",
  "ref_119_1",
  "ref_124_1",
  "ref_126_1",
);
cover("UnionTypeDefinition UnionMemberTypes", "ref_127_1", "ref_129_1");
cover(
  "EnumTypeDefinition EnumValuesDefinition EnumValueDefinition",
  "ref_121_1",
);
cover(
  "InputObjectTypeDefinition InputFieldsDefinition ScalarTypeDefinition",
  "ref_134_1",
  "ref_135_1",
);
cover(
  "DirectiveDefinition DirectiveLocations DirectiveLocation ExecutableDirectiveLocation TypeSystemDirectiveLocation",
  "directives on directives and stable locations",
  "ref_137_1",
  "ref_138_1",
);
