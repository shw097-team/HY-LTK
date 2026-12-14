# Method

1. Freeze inputs by digest; never edit sources in place.
2. Represent knowledge as typed records with append-only revisions and exact parent digests.
3. Bind every record to source spans; count only what a rerun reproduces.
4. Separate structural, semantic, formal and runtime evidence axes.
5. Keep stale/revoked records visible; never silently rebind.
6. Fail closed: candidate shape is not qualification or release.
