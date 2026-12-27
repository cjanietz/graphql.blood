#!/bin/sh
# Tape tests require the VM, so keep them outside the release package.
set -eu
dir=$(mktemp -d "${TMPDIR:-/tmp}/graphql-fuzz.XXXXXXXX")
trap 'rm -rf "$dir"' EXIT
cp ./*.blood "$dir/"
cp tests/upstream/utf8.blood.in "$dir/utf8_tests.blood"
cd "$dir"
blood test -k 'arbitrary utf8' --fuzz "${1:-500}"
