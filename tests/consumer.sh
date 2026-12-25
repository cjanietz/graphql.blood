#!/bin/sh
# Compile the public examples outside the library namespace.
set -eu
cd "$(dirname "$0")/.."
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
mkdir "$dir/graphql" "$dir/client"
cp -R ./*.blood examples tests "$dir/graphql/"
echo 'Workspace { members: ["client", "graphql"] }' > "$dir/workspace.blood"
echo 'Package { name: "client", deps: [Dep { name: "graphql", caps: [] }] }' > "$dir/client/package.blood"
for name in query schema traversal diagnostics options documents printing; do
    cp "examples/$name.blood.example" "$dir/client/${name}_tests.blood"
done
cd "$dir"
blood test -k 'consumer ' >results.log || { cat results.log; exit 1; }
cat results.log
grep -q 'passed=7 ' results.log
