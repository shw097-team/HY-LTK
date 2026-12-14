import copy, importlib.util, json, os, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "cli/hy_ltk_query.py"
FX = ROOT / "fixtures/synthetic_bundle.json"

def run(*args, bundle=FX):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    p = subprocess.run([sys.executable, str(CLI), str(bundle), *args],
                       capture_output=True, text=True, encoding="utf-8", env=env)
    return p.returncode, p.stdout


def mod():
    spec = importlib.util.spec_from_file_location("hy_ltk_q", CLI)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def bundle():
    return json.loads(FX.read_text(encoding="utf-8"))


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

    # ---- v1.1.2 wave-8 regressions -------------------------------------

    def test_transitive_stale_propagation(self):
        """A revoked -> B stale -> C stale (typed transitive invalidation)."""
        m = mod()
        b = bundle()
        base = next(r for r in b["records"] if r["id"] == "HY-SYN-STALE-001")
        child = copy.deepcopy(base)
        child["id"] = "HY-SYN-STALE-002"
        child["data"] = copy.deepcopy(base["data"])
        child["data"]["label"] = "stale grandchild"
        child["depends_on"] = [{"id": "HY-SYN-STALE-001", "revision": 1,
                                "type": "REQUIRES", "digest": m.digest(base)}]
        b["records"].append(child)
        v = m.validate(b)
        self.assertIn("HY-SYN-STALE-001", v["stale"])
        self.assertIn("HY-SYN-STALE-002", v["stale"])

    def test_dependency_revision_rejects_bool_float_and_str(self):
        for bad in (True, 1.0, "1", None):
            code, _ = self._mutate(
                lambda b, bad=bad: b["records"][-1]["depends_on"][0].update(
                    {"revision": bad}))
            self.assertEqual(code, 1, bad)

    def test_digest_trailing_newline_rejected(self):
        # Minimal bundle: no revision-2 parent digest can mask the defect.
        clean = "0" * 64
        b = {
            "schema_version": 1, "profile": "HY-LTK", "status": "CANDIDATE",
            "sources": [{"id": "S", "lines": 1, "sha256": clean}],
            "records": [{
                "id": "R", "revision": 1, "status": "CANDIDATE",
                "kind": "MAPPING", "parent_digest": None,
                "data": {"label": "x"}, "depends_on": [],
                "source_refs": [{"source_id": "S", "start": 1, "end": 1,
                                 "source_sha256": clean,
                                 "span_sha256": "1" * 64}],
            }],
        }
        b["sources"][0]["sha256"] = clean + "\n"
        b["records"][0]["source_refs"][0]["source_sha256"] = clean + "\n"
        p = ROOT / "fixtures/_badnewline.json"
        p.write_text(json.dumps(b), encoding="utf-8")
        try:
            code, out = run("validate", bundle=p)
        finally:
            p.unlink(missing_ok=True)
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out).get("status"), "INVALID")

    def test_wrong_root_type_is_structured_invalid(self):
        for bad in ([], "x", 1, None):
            p = ROOT / "fixtures/_badroot.json"
            p.write_text(json.dumps(bad), encoding="utf-8")
            try:
                code, out = run("validate", bundle=p)
            finally:
                p.unlink(missing_ok=True)
            self.assertEqual(code, 1, bad)
            self.assertEqual(json.loads(out).get("status"), "INVALID", bad)

    def test_wrong_container_types_are_structured_invalid(self):
        mutations = [
            lambda b: b.update({"records": {"x": 1}}),
            lambda b: b.update({"sources": {"x": 1}}),
            lambda b: b["records"][-1].update({"depends_on": "x"}),
            lambda b: b["records"][0].update({"source_refs": [["x"]]}),
            lambda b: b["records"][0].update({"source_refs": [{"x": 1}]}),
        ]
        for fn in mutations:
            p = ROOT / "fixtures/_badcontainer.json"
            b = bundle()
            fn(b)
            p.write_text(json.dumps(b), encoding="utf-8")
            try:
                code, out = run("validate", bundle=p)
            finally:
                p.unlink(missing_ok=True)
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(out).get("status"), "INVALID")

    def test_bad_parent_digest_rejected(self):
        """Real revision parent_digest, distinct from a dependency digest."""
        def bad_parent(b):
            rev2 = next(r for r in b["records"]
                        if r["id"] == "HY-SYN-REV-001" and r["revision"] == 2)
            rev2["parent_digest"] = "0" * 64
        code, _ = self._mutate(bad_parent)
        self.assertEqual(code, 1)

    def test_bad_dependency_digest_rejected(self):
        def bad_dep(b):
            b["records"][-1]["depends_on"][0]["digest"] = "0" * 64
        code, _ = self._mutate(bad_dep)
        self.assertEqual(code, 1)

    def test_empty_bundle_rejected(self):
        p = ROOT / "fixtures/_empty.json"
        p.write_text(json.dumps({"schema_version": 1, "profile": "HY-LTK",
                                 "status": "CANDIDATE", "sources": [],
                                 "records": []}), encoding="utf-8")
        try:
            code, out = run("validate", bundle=p)
        finally:
            p.unlink(missing_ok=True)
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out).get("status"), "INVALID")

    def test_record_missing_data_rejected_before_query(self):
        def drop_data(b):
            b["records"][0].pop("data", None)
        code, out = self._mutate(drop_data)
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out).get("status"), "INVALID")

    def test_missing_argument_is_structured(self):
        code, out = run("query")
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out).get("status"), "INVALID")

    def test_schema_version_bool_or_float_rejected(self):
        for bad in (True, 1.0):
            code, _ = self._mutate(
                lambda b, bad=bad: b.update({"schema_version": bad}))
            self.assertEqual(code, 1, bad)

if __name__ == "__main__":
    unittest.main()
