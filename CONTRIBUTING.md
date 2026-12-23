# Contributing to graphql.blood

Use Blood 0.0.20, Clang 16 or newer and Python 3. From the repository root
run the following checks before proposing a change.

```sh
export BLOOD_NO_VERDICT_CACHE=1
blood check
blood lint
blood test
blood test --release
sh tests/consumer.sh
python3 -B tests/upstream/test_check.py
python3 -B tests/upstream/check.py
python3 -B tests/upstream/check.py --release
```

Include the smallest input that reproduces a parser bug, the entry point,
options and expected tree or diagnostic. Remove credentials and customer
data. For sensitive reports follow [the security guidance](SECURITY.md).

Keep the library dependency-free. Update the [public API](docs/api.md)
and consumer examples when observable behavior changes. For upstream ports,
retain attribution and follow the [fixture guide](tests/upstream/README.md).
Use [runtime verification](docs/conformance.md) for fuzz and sanitizer checks
and the [local checklist](docs/readiness.md) for candidate review.
