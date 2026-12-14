#!/usr/bin/env python3
"""Standalone HY-LTK candidate query CLI (stdlib only).

Validates append-only revisions, exact parents and source references before
serving queries.  Candidate/history/revoked views are separated.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


def canon(b) -> bytes:
    return json.dumps(b, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def digest(o) -> str:
    return hashlib.sha256(canon(o)).hexdigest()


class Invalid(ValueError):
    pass


def validate(b) -> dict:
    if b.get("schema_version") != 1 or b.get("profile") != "HY-LTK":
        raise Invalid("schema/profile")
    if b.get("status") != "CANDIDATE":
        raise Invalid("release status")
    sources = {}
    for s in b.get("sources") or []:
        sid = s.get("id")
        if not isinstance(sid, str) or sid in sources:
            raise Invalid("source id")
        if not isinstance(s.get("lines"), int) or s["lines"] < 1:
            raise Invalid("source lines")
        sources[sid] = s
    versions = {}
    current = {}
    for r in b.get("records") or []:
        rid, rev = r.get("id"), r.get("revision")
        if not isinstance(rid, str) or not isinstance(rev, int) or rev < 1:
            raise Invalid("record id/rev")
        key = (rid, rev)
        if key in versions:
            raise Invalid("duplicate revision")
        refs = r.get("source_refs") or []
        if not refs:
            raise Invalid("missing source_refs")
        for ref in refs:
            src = sources.get(ref.get("source_id"))
            if not src:
                raise Invalid("unknown source")
            if not (1 <= ref.get("start", 0) <= ref.get("end", 0) <= src["lines"]):
                raise Invalid("span range")
            if not isinstance(ref.get("span_sha256"), str) or len(ref["span_sha256"]) != 64:
                raise Invalid("span digest")
        versions[key] = r
        if rid not in current or rev > current[rid]["revision"]:
            current[rid] = r
    for (rid, rev), r in versions.items():
        if rev == 1:
            if r.get("parent_digest") is not None:
                raise Invalid("first parent")
        else:
            prev = versions.get((rid, rev - 1))
            if not prev or digest(prev) != r.get("parent_digest"):
                raise Invalid("broken history")
    for r in versions.values():
        for dep in r.get("depends_on") or []:
            tgt = versions.get((dep.get("id"), dep.get("revision")))
            if not tgt or digest(tgt) != dep.get("digest"):
                raise Invalid("bad dependency")
    return {"sources": sources, "current": current, "versions": versions}


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("bundle")
    ap.add_argument("cmd", choices=["stats", "query", "show", "list", "history", "validate"])
    ap.add_argument("arg", nargs="?")
    a = ap.parse_args(argv)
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
                          "revisions": len(v["versions"]), "kinds": kinds},
                         ensure_ascii=False, indent=1))
        return 0
    if a.cmd == "query":
        hits = [rid for rid, r in sorted(cur.items())
                if r.get("status") not in {"REVOKED_CANDIDATE", "REJECTED_CANDIDATE"}
                and a.arg.casefold() in json.dumps(r["data"], ensure_ascii=False).casefold()]
        print(json.dumps({"query": a.arg, "hits": len(hits), "ids": hits[:50],
                          "scope": "current non-revoked only"}, ensure_ascii=False, indent=1))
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
