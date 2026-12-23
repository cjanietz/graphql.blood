# graphql.blood

A Blood library for GraphQL parsing, currently at the package scaffolding stage.
The `graphql` module has no external dependencies. Its smoke test checks that
the module compiles and runs under Blood. Parsing is still planned.

## Development

Use Blood 0.0.20 and Clang 16 or newer. On Apple silicon, the CI workflow
shows how to download and verify the pinned Blood archive. Keep the extracted
`std-store` directory beside the compiler and add that directory's parent to
your `PATH`.

From the repository root, run

```sh
blood -V
blood check
blood lint
blood test
```

The test summary should report one passing smoke test.
