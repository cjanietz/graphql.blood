# 0.1.0 draft release notes

This local candidate introduces a dependency-free GraphQL syntax parser
for Blood 0.0.20. Start with the [local examples](../README.md) and review
the [API](api.md) before integrating. Set finite input limits for untrusted
requests. The maximum supported nesting depth is 64.

The target is September 2026 syntax. Parsing does not validate names against
a schema or execute queries. Experimental fragment arguments are unsupported.
The [conformance review](conformance.md) covers 392 passing applicable
records, 66 exclusions and 111 grammar examples. Source line and branch
coverage remain unmeasured. The [timings](performance.md) describe one host
and carry no performance guarantee.

This draft describes an unpublished candidate. Consult the local readiness
report before distribution. The upstream fixture notice applies to imported
material only.
