import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "cli/hy_ltk_query.py"
FX = ROOT / "fixtures/synthetic_bundle.json"

def run(*args):
    p = subprocess.run([sys.executable, str(CLI), str(FX), *args],
                       capture_output=True, text=True)
    return p.returncode, p.stdout

class CliTests(unittest.TestCase):
    def test_stats(self):
        code, out = run("stats")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["records"], 2)

    def test_query_hit(self):
        code, out = run("query", "demo")
        self.assertEqual(code, 0)
        self.assertGreater(json.loads(out)["hits"], 0)

    def test_query_miss(self):
        code, _ = run("query", "zzz-no-hit")
        self.assertEqual(code, 1)

    def test_show(self):
        code, out = run("show", "HY-DEMO-ADR-001")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["kind"], "ADR")

    def test_list(self):
        code, out = run("list", "MAPPING")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["count"], 1)

if __name__ == "__main__":
    unittest.main()
