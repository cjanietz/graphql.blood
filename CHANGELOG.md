# Changelog

## 0.1.0 (2026-12-26)

First tagged release. See the [release notes](docs/release-notes.md) for
installation, examples and compatibility limits.

- Parse GraphQL operations, fragments, schema definitions and extensions.
- Parse standalone values, constants, type references and schema coordinates.
- Inspect ordered syntax trees, optional byte spans and first-error diagnostics.
- Set byte, token, comment and nesting limits without runtime dependencies.
- Index named documents, link fragment spreads across files and find the
  fragments used by one operation.
- Print deterministic UTF-8 with version 1 of the executable format, including
  a selected operation and its reachable fragments.
- Compile named SDL sources into a validated schema with borrowed lookups,
  built-in metadata and source-aware diagnostics.
- Load saved introspection JSON with explicit roots, metadata coverage,
  compatibility notices and diagnostics linked to JSON records.
- Validate operations against either a compiled SDL schema or an imported
  snapshot.
- Inspect variables, dependencies and typed response shapes for a validated
  operation, including conditional fields and concrete branches.

This release targets September 2026 syntax. Execution and experimental
fragment arguments are outside its scope.
