# graphql.blood v0.1.1

This patch updates the library for **Blood 0.0.25**. Use the standard store
from the [same release](https://github.com/anomalyco/blood/releases/tag/v0.0.25)
and Clang 16 or newer. The seven public namespaces, option defaults and
borrowing rules are unchanged. The library still needs no dependencies or
capability grants.

## Install

From a new client package, run

```sh
blood pkg add github:cjanietz/graphql.blood --name=graphql --tag=v0.1.1
blood pkg lock
blood pkg info graphql
```

For an [existing client](../README.md#upgrading-an-existing-client), review
the root toolchain selection, Git revision, content hash and grants. Rebuild
and test in debug and release. Check generated response shapes, validation
diagnostics and any persisted operation IDs in your own application.

## What changed

Analysis now borrows a named record before returning a variable name,
response key or discriminator. Validation copies a popped merge frame
before advancing it. Schema default checking borrows the syntax node so
the VM can handle deeply nested types without cloning the subtree. The
[public API](api.md) is unchanged. Keep the operation plan alive while
reading its views.

The [version 1 printer](api.md#executable-printing) retains the exact
111-byte Profile operation and 155-byte multi-file fixture. The parser
still targets September 2026 GraphQL syntax. Query execution and
experimental fragment arguments remain unsupported.

## Verification

All 862 native tests passed in debug, release, guarded, ASan and UBSan
runs. The eleven standalone examples passed with empty grants. The
[conformance results](conformance.md#blood-0025) cover the pinned
GraphQL.js comparisons, diagnostics, VM checks and fuzz tests.
Production line and branch coverage remain unmeasured. The
[performance results](performance.md#blood-0025) report host-specific
measurements separately from the previous release.

The [MIT license](../LICENSE) and [GraphQL.js fixture notice](../tests/upstream/LICENSE)
are unchanged. See the [v0.1.0 notes](release-notes.md) for the original release.
