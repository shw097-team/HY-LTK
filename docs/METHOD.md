# Method

- Freeze inputs by digest; never edit sources in place.
- Validate append-only revisions, exact parents, source digests, dependency
  types/digests and derivation acyclicity.
- Reject bools/negative/floats where integers are required; reject promoted
  statuses and unknown kinds.
- Propagate stale state from revoked/rejected dependencies; exclude stale rows
  from eligible queries while keeping history visible.
- Candidate != qualified != release.
