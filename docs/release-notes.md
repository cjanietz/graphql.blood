# 0.1.0 draft release notes

This candidate includes a dependency-free GraphQL parser for Blood 0.0.20.
For schema lookup, validation and analysis, [compile SDL](api.md#schema-compilation)
or [load a saved introspection response](api.md#importing-a-saved-introspection-result).
The importer defaults to strict mode and reports any compatibility
assumptions. Control the export query to include deprecated members.
Start with the [local examples](../README.md) and review
the [API](api.md) before integrating. Set finite input limits for untrusted
requests. GraphQL nesting is capped at 64. The importer separately caps
JSON at 128 open containers.

The target is September 2026 syntax. Parsing does not validate names against
a schema or execute queries. Experimental fragment arguments are unsupported.
The [conformance review](conformance.md) covers 392 passing applicable
records, 66 exclusions, 111 grammar examples and separate native inventories
for the printer, compiler, validation, analysis and introspection importer.
Source line and branch coverage remain unmeasured. The [timings](performance.md)
describe one host and carry no performance guarantee.

The source is available under the [MIT license](../LICENSE). These notes
are a draft for a future tagged release. The upstream fixture notice applies
to imported material only.
