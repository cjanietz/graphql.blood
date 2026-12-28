# Contributing to graphql.blood

Use Blood **0.0.26**, Clang 16 or newer and Python 3. Run the following in a
clean copy of the repository. This Apple silicon example matches
[CI](.github/workflows/ci.yml) and uses the Xcode command line tools. On
other hosts, select the matching [release archive and SHA-256](https://github.com/anomalyco/blood/releases/tag/v0.0.26).
Keep `blood`, `share/` and the sealed `std-store/` together. The archive
download is the only network step. A previously downloaded archive with
the same checksum also works.

```sh
(
set -eu
test "$(uname -m)" = arm64
clang --version
root=$(mktemp -d "${TMPDIR:-/tmp}/graphql-checks.XXXXXXXX")
trap 'chmod -R u+w "$root" && rm -rf "$root"' EXIT
mkdir "$root/toolchain" "$root/home" "$root/cache" "$root/tmp"
sha=d057a989731a975d68da322a5cee546b72dff5a0553ae9a7df0bf3cdbe2bf028
curl -fsSL --retry 3 https://github.com/anomalyco/blood/releases/download/v0.0.26/blood-0.0.26-macos-arm64.tar.gz -o "$root/blood.tar.gz"
echo "$sha  $root/blood.tar.gz" | shasum -a 256 -c -
tar -xzf "$root/blood.tar.gz" -C "$root/toolchain"
test -x "$root/toolchain/blood"
test -s "$root/toolchain/share/migrations/to-0.0.26.blood"
chmod -R a-w "$root/toolchain/std-store"

env -i HOME="$root/home" TMPDIR="$root/tmp" \
  PATH="$root/toolchain:/usr/bin:/bin:/usr/sbin:/sbin" \
  BLOOD_TOOLCHAIN=local BLOOD_TOOLCHAIN_AUTO=0 \
  BLOOD_JOBS=2 BLOOD_THREADS=2 \
  BLOOD_STD_STORE="$root/toolchain/std-store" BLOOD_CACHE_DIR="$root/cache" \
  BLOOD_NO_VERDICT_CACHE=1 BLOOD_TEST_TIMEOUT_MS=60000 \
  /bin/sh -eu <<'CHECKS'
test -s "$BLOOD_STD_STORE/sysroot.k2" || { echo 'Missing bundled Blood standard store' >&2; exit 1; }
test "$(command -v blood)" = "$(dirname "$BLOOD_STD_STORE")/blood" || { echo 'Select Blood from the verified archive' >&2; exit 1; }
blood -V
blood --json --version | python3 -c '
import json, sys
v = json.load(sys.stdin)
print(v)
if not v["ok"] or v["version"] != "0.0.26":
    sys.exit("Expected Blood 0.0.26")'
blood check
blood lint
blood test
blood test --release
sh tests/consumer.sh
python3 -B tests/upstream/test_check.py
python3 -B tests/upstream/check.py
python3 -B tests/upstream/check.py --release
CHECKS
)
```

The clean environment removes inherited dispatch, database, object and
package cache overrides. The cold check opens the store. A version string
alone cannot verify it. Each test must run even when compiled objects
are reusable. Keep these settings for additional checks, adding Node
22.24.0 to the isolated path for the optional reference comparisons.
The standalone package has no dependency lock or update step.

Include the smallest input that reproduces a parser bug, the entry point,
options and expected tree or diagnostic. Remove credentials and customer
data. For sensitive reports follow [the security guidance](SECURITY.md).

Keep the library dependency-free. Update the [public API](docs/api.md)
and consumer examples when observable behavior changes. For upstream ports,
retain attribution and follow the [fixture guide](tests/upstream/README.md).
Use [runtime verification](docs/conformance.md) for fuzz and sanitizer checks
and the [local checklist](docs/readiness.md) for candidate review.
