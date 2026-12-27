#!/bin/sh
# Compile the public examples outside the library namespace.
set -eu
cd "$(dirname "$0")/.."
dir=$(mktemp -d "${TMPDIR:-/tmp}/graphql-consumer.XXXXXXXX")
trap 'rm -rf "$dir"' EXIT
mkdir "$dir/graphql" "$dir/client"
cp -R ./*.blood examples tests "$dir/graphql/"
echo 'Workspace { members: ["client", "graphql"] }' > "$dir/workspace.blood"
echo 'Package { name: "client", deps: [Dep { name: "graphql", caps: [] }] }' > "$dir/client/package.blood"
set -- query schema traversal diagnostics options documents printing compiled_schema validation analysis introspection
for name in "$@"; do
    cp "examples/$name.blood.example" "$dir/client/${name}_tests.blood"
done
cd "$dir"
blood test -k 'consumer ' >results.log || { cat results.log; exit 1; }
cat results.log
grep -q "passed=$# " results.log
