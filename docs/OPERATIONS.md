# Operations

Commands: `validate`, `stats`, `query`, `show`, `history`, `list`.

- `validate` returns exit 1 with a structured error on malformed bundles.
- `query` serves current non-revoked non-stale rows only.
- `show`/`history` keep revoked and stale revisions visible for audit.
- CI runs only the public synthetic fixture with read-only permissions.
