# Method

- Freeze inputs by digest; never edit sources in place.
- Validate append-only revisions, exact parents, source digests, dependency
  types/digests and derivation acyclicity.
- Reject bools/negative/floats where integers are required; reject promoted
  statuses and unknown kinds.
- Propagate stale state transitively from revoked/rejected dependencies
  (fixpoint); exclude stale rows from eligible queries while keeping history
  visible.
- Digests are strict strings of exactly 64 lowercase hex characters
  (`fullmatch`); a trailing newline is invalid.
- Candidate != qualified != release.
