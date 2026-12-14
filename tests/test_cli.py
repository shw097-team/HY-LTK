import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "cli/hy_ltk_query.py"
FX = ROOT / "fixtures/synthetic_bundle.json"

def run(*args, bundle=FX):
    p = subprocess.run([sys.executable, str(CLI), str(bundle), *args],
                       capture_output=True, text=True)
    return p.returncode, p.stdout

class CliTests(unittest.TestCase):
    def test_validate(self):
        code, out = run("validate")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["status"], "VALID")

    def test_stats(self):
        code, out = run("stats")
        self.assertEqual(code, 0)
        self.assertGreaterEqual(json.loads(out)["records"], 13)

    def test_query_multi_sense(self):
        for term in ("佛", "眾生", "菩薩", "修行", "善根", "成佛"):
            code, out = run("query", term)
            self.assertEqual(code, 0, term)
            self.assertGreater(json.loads(out)["hits"], 0, term)

    def test_revoked_excluded_but_history_visible(self):
        code, out = run("query", "revokedterm")
        self.assertEqual(code, 1)
        code, out = run("history", "HY-SYN-REV-001")
        self.assertEqual(code, 0)
        statuses = [x["status"] for x in json.loads(out)["history"]]
        self.assertIn("REVOKED_CANDIDATE", statuses)
        code, out = run("show", "HY-SYN-REV-001")
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out)), 2)

    def test_bad_parent_rejected(self):
        import copy
        b = json.loads(FX.read_text(encoding="utf-8"))
        bad = copy.deepcopy(b)
        bad["records"][-1]["depends_on"][0]["digest"] = "0" * 64
        p = ROOT / "fixtures/_bad.json"
        p.write_text(json.dumps(bad), encoding="utf-8")
        try:
            code, out = run("validate", bundle=p)
            self.assertEqual(code, 1)
        finally:
            p.unlink(missing_ok=True)

    def test_duplicate_revision_rejected(self):
        import copy
        b = json.loads(FX.read_text(encoding="utf-8"))
        bad = copy.deepcopy(b)
        bad["records"].append(copy.deepcopy(bad["records"][0]))
        p = ROOT / "fixtures/_dup.json"
        p.write_text(json.dumps(bad), encoding="utf-8")
        try:
            code, _ = run("validate", bundle=p)
            self.assertEqual(code, 1)
        finally:
            p.unlink(missing_ok=True)

    def _mutate(self, fn):
        import copy
        b = json.loads(FX.read_text(encoding="utf-8"))
        bad = copy.deepcopy(b)
        fn(bad)
        p = ROOT / "fixtures/_mut.json"
        p.write_text(json.dumps(bad), encoding="utf-8")
        try:
            return run("validate", bundle=p)
        finally:
            p.unlink(missing_ok=True)

    def test_pub_p01_source_digest_mismatch(self):
        code, _ = self._mutate(lambda b: b["records"][0]["source_refs"][0].update(
            {"source_sha256": "1" * 64}))
        self.assertEqual(code, 1)

    def test_pub_p01_span_hex_strict(self):
        code, _ = self._mutate(lambda b: b["records"][0]["source_refs"][0].update(
            {"span_sha256": "z" * 64}))
        self.assertEqual(code, 1)

    def test_pub_p02_bool_and_type(self):
        code, _ = self._mutate(lambda b: b["records"][0].update({"revision": True}))
        self.assertEqual(code, 1)
        code, _ = self._mutate(lambda b: b["records"][0]["source_refs"][0].update(
            {"start": True}))
        self.assertEqual(code, 1)
        code, _ = self._mutate(lambda b: b["sources"][0].update({"lines": True}))
        self.assertEqual(code, 1)

    def test_pub_p03_qualified_status_rejected(self):
        code, _ = self._mutate(lambda b: b["records"][0].update({"status": "QUALIFIED"}))
        self.assertEqual(code, 1)

    def test_pub_p04_dependency_type(self):
        code, _ = self._mutate(lambda b: b["records"][-1]["depends_on"][0].update(
            {"type": "CAUSES"}))
        self.assertEqual(code, 1)

    def test_pub_p05_revoked_stale_propagation(self):
        code, out = run("stats")
        self.assertEqual(code, 0)
        self.assertIn("HY-SYN-STALE-001", json.loads(out)["stale"])
        code, _ = run("query", "stale strongly")
        self.assertEqual(code, 1)

    def test_pub_p06_unknown_source_and_empty_refs(self):
        code, _ = self._mutate(lambda b: b["records"][0]["source_refs"][0].update(
            {"source_id": "SRC-UNKNOWN"}))
        self.assertEqual(code, 1)
        code, _ = self._mutate(lambda b: b["records"][0].update({"source_refs": []}))
        self.assertEqual(code, 1)

    def test_pub_p06_malformed_json(self):
        p = ROOT / "fixtures/_badjson.json"
        p.write_text("{not json", encoding="utf-8")
        try:
            code, _ = run("validate", bundle=p)
            self.assertEqual(code, 1)
        finally:
            p.unlink(missing_ok=True)

if __name__ == "__main__":
    unittest.main()
