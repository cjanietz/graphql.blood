# Changelog

## 0.1.0 (unreleased)

- Parse GraphQL operations, fragments, schema definitions and extensions.
- Parse standalone values, constants, type references and schema coordinates.
- Inspect ordered syntax trees, optional byte spans and first-error diagnostics.
- Set byte, token, comment and nesting limits without runtime dependencies.
- Compile named SDL sources into a validated schema with borrowed lookups,
  built-in metadata and source-aware diagnostics.

This candidate targets September 2026 syntax. Operation validation,
execution and experimental fragment arguments are outside its scope.
