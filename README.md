# HY-LTK — candidate research projection

Status: **CANDIDATE / FAIL-CLOSED**. This repository is a bounded public
projection of a local research harness; it is not a release, not a data
authority, and not a second runtime.

## Scope
- Own code only: strict bundle validator, query CLI, synthetic fixtures,
  candidate CI, method/operations docs.
- No source texts, private corpus, holdout, credentials, or logs.
- Public validation is metadata/synthetic only; it cannot certify source truth.

## Quick start
```bash
python cli/hy_ltk_query.py fixtures/synthetic_bundle.json validate
python cli/hy_ltk_query.py fixtures/synthetic_bundle.json stats
python -m unittest discover -s tests -v
```

## Limits
Candidate/qualified/revoked separation is enforced, but no independent issuer
exists here. Formal release remains FAIL-CLOSED.
