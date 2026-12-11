"""Tier-1 evals for extract_pdf.py — no LLM, pure script contract."""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.abspath(os.path.join(HERE, "..", ".."))
SCRIPT = os.path.join(SKILL, "scripts", "extract_pdf.py")
FIX = os.path.join(SKILL, "assets", "fixtures")
_d = SKILL
VENV = ""
for _ in range(4):
    _c = os.path.join(_d, "pdf-to-excel-workspace", ".venv", "bin", "python")
    if os.path.exists(_c):
        VENV = _c
        break
    _d = os.path.dirname(_d)
PY = os.environ.get("PYTHON", VENV if VENV else sys.executable)


def run_extract(pdf, extra=None):
    cmd = [PY, SCRIPT, "--input", pdf] + (extra or [])
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    return p


def golden(name):
    with open(os.path.join(FIX, "expected", name), encoding="utf-8") as f:
        return json.load(f)


class TestExtract(unittest.TestCase):

    def test_text_invoice_fields_totals_table(self):
        p = run_extract(os.path.join(FIX, "invoice_text.pdf"))
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)
        self.assertFalse(data["degraded"])
        self.assertEqual(data["fields"]["invoice_number"]["value"], "INV-2026-0114")
        self.assertEqual(data["fields"]["date"]["value"], "2026-11-02")
        self.assertEqual(data["fields"]["vendor"]["value"], "Nordwind Supply GmbH")
        self.assertAlmostEqual(data["totals"]["total"], 1240.00, places=2)
        self.assertAlmostEqual(data["totals"]["grand_total"], 1488.00, places=2)
        self.assertEqual(len(data["tables"]), 1)
        t = data["tables"][0]
        self.assertIn("Item", t["headers"]); self.assertIn("Amount", t["headers"])
        self.assertEqual(len(t["rows"]), 3)
        g = golden("golden_invoice_text.json")
        self.assertEqual([r[0] for r in t["rows"]], [r[0] for r in g["tables"][0]["rows"]])

    def test_tables_sample_ten_rows(self):
        p = run_extract(os.path.join(FIX, "tables_sample.pdf"))
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)
        self.assertFalse(data["degraded"])
        self.assertEqual(len(data["tables"][0]["rows"]), 10)
        g = golden("golden_tables_sample.json")
        self.assertEqual(data["tables"][0]["headers"], g["tables"][0]["headers"])

    def test_scan_flagged_not_silent(self):
        p = run_extract(os.path.join(FIX, "scan_sample.pdf"))
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)
        self.assertTrue(data["degraded"], "image-only PDF must be flagged degraded")
        self.assertTrue(any("text layer" in n or "OCR" in n for n in data["notes"]))

    def test_corrupt_file_errors_loudly(self):
        bad = os.path.join(FIX, "expected", "_corrupt.pdf")
        with open(bad, "wb") as f:
            f.write(b"%PDF-1.4 this is not really a pdf")
        p = run_extract(bad)
        os.remove(bad)
        self.assertEqual(p.returncode, 1)
        data = json.loads(p.stdout)
        self.assertIn("error", data)

    def test_json_stable_against_golden(self):
        p = run_extract(os.path.join(FIX, "invoice_text.pdf"))
        data = json.loads(p.stdout)
        g = golden("golden_invoice_text.json")
        for k in ("fields", "totals", "degraded", "recipe"):
            self.assertEqual(data[k], g[k], f"mismatch in {k}")


if __name__ == "__main__":
    unittest.main()
