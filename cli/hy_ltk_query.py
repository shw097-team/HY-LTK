#!/usr/bin/env python3
"""Minimal standalone HY-LTK candidate query CLI (stdlib only)."""
import argparse, hashlib, json, sys
from pathlib import Path

def canon(b):
    return json.dumps(b, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")

def load(p):
    b = json.loads(Path(p).read_text(encoding="utf-8"))
    return b

def rows(b):
    cur = {}
    for r in b["records"]:
        if r["id"] not in cur or r["revision"] > cur[r["id"]]["revision"]:
            cur[r["id"]] = r
    return cur

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("bundle")
    ap.add_argument("cmd", choices=["stats", "query", "show", "list"])
    ap.add_argument("arg", nargs="?")
    a = ap.parse_args(argv)
    b = load(a.bundle)
    cur = rows(b)
    if a.cmd == "stats":
        kinds = {}
        for r in cur.values():
            kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
        print(json.dumps({"digest": hashlib.sha256(canon(b)).hexdigest(),
                          "records": len(cur), "revisions": len(b["records"]),
                          "kinds": kinds}, ensure_ascii=False, indent=1))
        return 0
    if a.cmd == "query":
        hits = [rid for rid, r in sorted(cur.items())
                if a.arg.casefold() in json.dumps(r["data"], ensure_ascii=False).casefold()]
        print(json.dumps({"query": a.arg, "hits": len(hits), "ids": hits[:50]},
                         ensure_ascii=False, indent=1))
        return 0 if hits else 1
    if a.cmd == "show":
        r = cur.get(a.arg)
        if not r:
            print(json.dumps({"error": "not found"}, ensure_ascii=False))
            return 1
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0
    items = [rid for rid, r in sorted(cur.items()) if r["kind"] == a.arg]
    print(json.dumps({"kind": a.arg, "count": len(items), "ids": items},
                     ensure_ascii=False, indent=1))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
