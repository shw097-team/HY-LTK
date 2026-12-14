# HY-LTK — Huayan Living Translation Knowledgebase (candidate research projection)

Status: **CANDIDATE / FAIL-CLOSED**. This repository is a research and
engineering projection, not a release, not a second runtime, and not a data
authority.

## What this is
- A reproducible local knowledge-engineering harness for a Huayan-corpus
  candidate knowledge base: typed records, append-only revisions, source-bound
  spans, stale propagation, and a small query CLI.
- Published material is limited to our own code, synthetic fixtures, method
  documentation, and aggregate evidence.

## What this is not
- It does not contain source texts, discussion exports, blueprints, holdout or
  gold data, credentials, or private logs.
- Independent review, native real-use, and authorized release are MISSING.

## Quick start
```bash
python cli/hy_ltk_query.py fixtures/synthetic_bundle.json stats
python cli/hy_ltk_query.py fixtures/synthetic_bundle.json query concept
python -m unittest discover -s tests -v
```

## Rebuilding the private corpus
The private corpus is rebuilt lawfully from its own sources by the owner; this
repo intentionally ships no fetch scripts for restricted texts. Rights for any
external edition must be checked before use.

Generated: 2026-12-14T06:35:02+00:00
