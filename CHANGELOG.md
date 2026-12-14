# Changelog

## Wave 8 (2026-12-14, v1.1.2 acceptance overlay)
- Typed transitive invalidation: revoked -> stale -> stale (fixpoint).
- Dependency revisions must be real integers (bool/float/string rejected).
- Digest fields require strict `str` fullmatch of 64 lowercase hex; trailing
  newline rejected everywhere.
- Wrong JSON root/containers and missing `data` return structured `INVALID`
  instead of a traceback; empty bundles and missing CLI arguments rejected.
- Separate regression tests for bad revision `parent_digest` and bad
  dependency digest.
- 25 public tests (11 new negative groups); still synthetic/read-only.

## Wave 5 (2026-12-14, v1.1.1 bounded closure)
- Strict source digest/hex/type/status/dependency validation; cycle detection.
- Revoked stale propagation; eligible query excludes stale rows.
- 14 public tests (7 new negative groups).
- Summary regenerated from private receipts; missing private sources disclosed
  as a scope limit, not as a pass.

## Wave 4
- Validator/CLI, synthetic multi-sense fixture, pinned CI.
