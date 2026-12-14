#!/usr/bin/env python3
"""Standalone HY-LTK candidate query CLI (stdlib only).

Validates append-only revisions, exact parents and source references before
serving queries.  Candidate/history/revoked views are separated.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


def canon(b) -> bytes:
    return json.dumps(b, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def digest(o) -> str:
    return hashlib.sha256(canon(o)).hexdigest()


class Invalid(ValueError):
    pass


HEX = re.compile(r"[0-9a-f]{64}")
STATUSES = {"CANDIDATE", "OPEN", "REJECTED_CANDIDATE", "REVOKED_CANDIDATE"}
KINDS = {"MAPPING", "RELATION_RULE", "PATTERN", "HYPOTHESIS", "ADR",
         "REGRESSION", "ARTIFACT", "CHAPTER", "QUESTION",
         "HISTORICAL_MAPPING", "RULE", "CLOSURE"}
DEPS = {"DERIVED_FROM", "USES_RULE", "REQUIRES", "VERIFIED_AGAINST",
        "TARGETS_CONTRACT", "SUPERSEDES"}


def is_int(x):
    return type(x) is int


def is_hex64(x):
    """Strict: a real str of exactly 64 lowercase hex chars, no newline."""
    return isinstance(x, str) and HEX.fullmatch(x) is not None


def validate(b) -> dict:
    if not isinstance(b, dict):
        raise Invalid("root must be an object")
    if not is_int(b.get("schema_version")) or b.get("schema_version") != 1 \
            or b.get("profile") != "HY-LTK":
        raise Invalid("schema/profile")
    if b.get("status") != "CANDIDATE":
        raise Invalid("release status")
    raw_sources = b.get("sources")
    if not isinstance(raw_sources, list):
        raise Invalid("sources container")
    if not raw_sources:
        raise Invalid("empty sources")
    sources = {}
    for s in raw_sources:
        if not isinstance(s, dict):
            raise Invalid("source type")
        sid = s.get("id")
        if not isinstance(sid, str) or sid in sources:
            raise Invalid("source id")
        if not is_int(s.get("lines")) or s["lines"] < 1:
            raise Invalid("source lines")
        if not is_hex64(s.get("sha256")):
            raise Invalid("source sha256")
        sources[sid] = s
    raw_records = b.get("records")
    if not isinstance(raw_records, list):
        raise Invalid("records container")
    if not raw_records:
        raise Invalid("empty records")
    versions = {}
    current = {}
    for r in raw_records:
        if not isinstance(r, dict):
            raise Invalid("record type")
        rid, rev = r.get("id"), r.get("revision")
        if not isinstance(rid, str) or not is_int(rev) or rev < 1:
            raise Invalid("record id/rev")
        if r.get("status") not in STATUSES:
            raise Invalid("record status")
        if r.get("kind") not in KINDS:
            raise Invalid("record kind")
        if not isinstance(r.get("data"), dict):
            raise Invalid("record data")
        key = (rid, rev)
        if key in versions:
            raise Invalid("duplicate revision")
        refs = r.get("source_refs")
        if not isinstance(refs, list) or not refs:
            raise Invalid("missing source_refs")
        for ref in refs:
            if not isinstance(ref, dict):
                raise Invalid("source ref type")
            src = sources.get(ref.get("source_id"))
            if not src:
                raise Invalid("unknown source")
            if not is_int(ref.get("start")) or not is_int(ref.get("end")):
                raise Invalid("span type")
            if ref.get("source_sha256") != src.get("sha256"):
                raise Invalid("source digest mismatch")
            if not (1 <= ref["start"] <= ref["end"] <= src["lines"]):
                raise Invalid("span range")
            if not is_hex64(ref.get("span_sha256")):
                raise Invalid("span digest")
        deps = r.get("depends_on")
        if deps is not None and not isinstance(deps, list):
            raise Invalid("depends_on container")
        for dep in deps or []:
            if not isinstance(dep, dict):
                raise Invalid("dependency type")
            if not isinstance(dep.get("id"), str):
                raise Invalid("dependency id")
            if not is_int(dep.get("revision")) or dep["revision"] < 1:
                raise Invalid("dependency revision")
        versions[key] = r
        if rid not in current or rev > current[rid]["revision"]:
            current[rid] = r
    for (rid, rev), r in versions.items():
        if rev == 1:
            if r.get("parent_digest") is not None:
                raise Invalid("first parent")
        else:
            prev = versions.get((rid, rev - 1))
            if not prev or not is_hex64(r.get("parent_digest")) \
                    or digest(prev) != r.get("parent_digest"):
                raise Invalid("broken history")
    for r in versions.values():
        for dep in r.get("depends_on") or []:
            if dep.get("type") not in DEPS:
                raise Invalid("dependency type")
            if not is_hex64(dep.get("digest")):
                raise Invalid("dependency digest")
            tgt = versions.get((dep.get("id"), dep.get("revision")))
            if not tgt or digest(tgt) != dep.get("digest"):
                raise Invalid("bad dependency")
    # derivation cycle detection
    graph = {}
    for (rid, rev), r in versions.items():
        graph[(rid, rev)] = [(d["id"], d["revision"]) for d in r.get("depends_on") or []]
    state = {}

    def dfs(node):
        if state.get(node) == 1:
            raise Invalid("derivation cycle")
        if state.get(node) == 2:
            return
        state[node] = 1
        for nxt in graph.get(node, []):
            dfs(nxt)
        state[node] = 2

    for node in graph:
        dfs(node)
    # Fixpoint: a record is stale if any dependency is missing, pinned to an
    # older revision, revoked/rejected, or itself stale (typed transitive
    # invalidation).  One pass would leave grandchildren silently current.
    stale = set()
    changed = True
    while changed:
        changed = False
        for rid, r in current.items():
            if rid in stale:
                continue
            for dep in r.get("depends_on") or []:
                t = current.get(dep.get("id"))
                if (not t or t.get("revision") != dep.get("revision")
                        or t.get("status") in {"REVOKED_CANDIDATE", "REJECTED_CANDIDATE"}
                        or dep.get("id") in stale):
                    stale.add(rid)
                    changed = True
                    break
    return {"sources": sources, "current": current, "versions": versions,
            "stale": stale}


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("bundle")
    ap.add_argument("cmd", choices=["stats", "query", "show", "list", "history", "validate"])
    ap.add_argument("arg", nargs="?")
    a = ap.parse_args(argv)
    needs_arg = {"query", "show", "list", "history"}
    if a.cmd in needs_arg and a.arg is None:
        print(json.dumps({"error": "missing argument", "command": a.cmd,
                          "status": "INVALID"}, ensure_ascii=False))
        return 2
    try:
        b = load(a.bundle)
        v = validate(b)
    except (Invalid, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc), "status": "INVALID"}, ensure_ascii=False))
        return 1
    cur = v["current"]
    if a.cmd == "validate":
        print(json.dumps({"status": "VALID", "records": len(cur),
                          "revisions": len(v["versions"]),
                          "digest": digest(b)}, ensure_ascii=False, indent=1))
        return 0
    if a.cmd == "stats":
        kinds = {}
        for r in cur.values():
            kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
        print(json.dumps({"digest": digest(b), "records": len(cur),
                          "revisions": len(v["versions"]), "kinds": kinds,
                          "stale": sorted(v["stale"])},
                         ensure_ascii=False, indent=1))
        return 0
    if a.cmd == "query":
        hits = [rid for rid, r in sorted(cur.items())
                if r.get("status") not in {"REVOKED_CANDIDATE", "REJECTED_CANDIDATE"}
                and rid not in v["stale"]
                and a.arg.casefold() in json.dumps(r["data"], ensure_ascii=False).casefold()]
        print(json.dumps({"query": a.arg, "hits": len(hits), "ids": hits[:50],
                          "scope": "current non-revoked non-stale only"},
                         ensure_ascii=False, indent=1))
        return 0 if hits else 1
    if a.cmd == "show":
        rows = [r for r in v["versions"].values() if r["id"] == a.arg]
        if not rows:
            print(json.dumps({"error": "not found"}, ensure_ascii=False))
            return 1
        print(json.dumps(sorted(rows, key=lambda r: r["revision"]),
                         ensure_ascii=False, indent=1))
        return 0
    if a.cmd == "history":
        rows = [{"revision": r["revision"], "status": r["status"],
                 "digest": digest(r)} for r in v["versions"].values() if r["id"] == a.arg]
        print(json.dumps({"id": a.arg, "history": sorted(rows, key=lambda x: x["revision"])},
                         ensure_ascii=False, indent=1))
        return 0
    items = [rid for rid, r in sorted(cur.items()) if r["kind"] == a.arg]
    print(json.dumps({"kind": a.arg, "count": len(items), "ids": items},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
