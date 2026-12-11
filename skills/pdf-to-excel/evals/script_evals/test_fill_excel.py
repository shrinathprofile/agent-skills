"""Tier-1 evals for fill_excel.py — spec following, reconciliation, run-log."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime

from openpyxl import load_workbook

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.abspath(os.path.join(HERE, "..", ".."))
FIX = os.path.join(SKILL, "assets", "fixtures")
SCRIPTS = os.path.join(SKILL, "scripts")
_d = SKILL
VENV = ""
for _ in range(4):
    _c = os.path.join(_d, "pdf-to-excel-workspace", ".venv", "bin", "python")
    if os.path.exists(_c):
        VENV = _c
        break
    _d = os.path.dirname(_d)
PY = os.environ.get("PYTHON", VENV if VENV else sys.executable)


def extract_to(out, pdf):
    subprocess.run([PY, os.path.join(SCRIPTS, "extract_pdf.py"), "--input", pdf, "--out", out],
                   check=True, capture_output=True, text=True, timeout=120)


def fill(extraction, spec, out, extra=None):
    cmd = [PY, os.path.join(SCRIPTS, "fill_excel.py"),
           "--extraction", extraction, "--spec", spec, "--out", out] + (extra or [])
    return subprocess.run(cmd, capture_output=True, text=True, timeout=120)


class TestFillExcel(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.extraction = os.path.join(self.tmp, "extraction.json")
        extract_to(self.extraction, os.path.join(FIX, "invoice_text.pdf"))
        self.spec = os.path.join(FIX, "spec_invoice.json")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_happy_path_spec_followed(self):
        out = os.path.join(self.tmp, "tracker.xlsx")
        p = fill(self.extraction, self.spec, out)
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        wb = load_workbook(out)
        ws = wb["Extracted"]
        headers = [c.value for c in ws[1]]
        self.assertEqual(headers, ["Invoice No", "Date", "Vendor", "Item", "Amount"])
        # sort desc by Amount: Consulting 1000, Hosting 150, Support 90
        amounts = [ws.cell(row=r, column=5).value for r in (2, 3, 4)]
        self.assertEqual(amounts, [1000.0, 150.0, 90.0])
        # totals row is a live formula, not a hardcoded number
        self.assertTrue(str(ws.cell(row=5, column=5).value).startswith("=SUM("))
        # real date cell, not a string
        self.assertIsInstance(ws.cell(row=2, column=2).value, datetime)
        self.assertIn("_RunLog", wb.sheetnames)
        log = wb["_RunLog"]
        self.assertEqual(log.cell(row=2, column=4).value, 3)
        self.assertIn("ok", log.cell(row=2, column=5).value)

    def test_guidance_change_changes_output(self):
        """The open-skill test: same PDF, different guidance, different workbook."""
        with open(self.spec, encoding="utf-8") as f:
            spec = json.load(f)
        spec["columns"] = [c for c in spec["columns"] if c["target"] != "Vendor"]
        spec["sort"] = {"by": "Amount", "order": "asc"}
        spec2 = os.path.join(self.tmp, "spec2.json")
        with open(spec2, "w", encoding="utf-8") as f:
            json.dump(spec, f)
        out = os.path.join(self.tmp, "tracker2.xlsx")
        p = fill(self.extraction, spec2, out)
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        wb = load_workbook(out)
        ws = wb["Extracted"]
        headers = [c.value for c in ws[1]]
        self.assertNotIn("Vendor", headers)
        amounts = [ws.cell(row=r, column=4).value for r in (2, 3, 4)]
        self.assertEqual(amounts, [90.0, 150.0, 1000.0])

    def test_totals_mismatch_refuses(self):
        with open(self.extraction, encoding="utf-8") as f:
            data = json.load(f)
        data["totals"]["total"] = 9999.0  # the document lied / extraction wrong
        bad = os.path.join(self.tmp, "bad_extraction.json")
        with open(bad, "w", encoding="utf-8") as f:
            json.dump(data, f)
        out = os.path.join(self.tmp, "should_not_exist.xlsx")
        p = fill(bad, self.spec, out)
        self.assertEqual(p.returncode, 1)
        self.assertIn("totals mismatch", p.stdout)
        self.assertFalse(os.path.exists(out))
        # explicit override writes, and the run log records it
        p2 = fill(bad, self.spec, out, ["--allow-mismatch"])
        self.assertEqual(p2.returncode, 0)
        wb = load_workbook(out)
        self.assertIn("ALLOWED_MISMATCH", wb["_RunLog"].cell(row=2, column=5).value)

    def test_invalid_spec_itemized(self):
        with open(self.spec, encoding="utf-8") as f:
            spec = json.load(f)
        spec["columns"].append({"target": "Ghost", "source": "NotAHeader"})
        for c in spec["columns"]:
            if c["target"] == "Amount":
                c["type"] = "blob"  # column-level type is the effective one
        bad = os.path.join(self.tmp, "spec_bad.json")
        with open(bad, "w", encoding="utf-8") as f:
            json.dump(spec, f)
        out = os.path.join(self.tmp, "no.xlsx")
        p = fill(self.extraction, bad, out)
        self.assertEqual(p.returncode, 1)
        self.assertIn("invalid spec", p.stdout)
        self.assertIn("NotAHeader", p.stdout)
        self.assertIn("blob", p.stdout)
        self.assertFalse(os.path.exists(out))

    def test_idempotent(self):
        out1 = os.path.join(self.tmp, "a.xlsx")
        out2 = os.path.join(self.tmp, "b.xlsx")
        self.assertEqual(fill(self.extraction, self.spec, out1).returncode, 0)
        self.assertEqual(fill(self.extraction, self.spec, out2).returncode, 0)
        wb1, wb2 = load_workbook(out1), load_workbook(out2)
        for row in range(1, 6):
            for col in range(1, 6):
                self.assertEqual(
                    wb1["Extracted"].cell(row=row, column=col).value,
                    wb2["Extracted"].cell(row=row, column=col).value)

    def test_corrupt_extraction_rejected(self):
        bad = os.path.join(self.tmp, "corrupt.json")
        with open(bad, "w", encoding="utf-8") as f:
            json.dump({"error": "could not read x"}, f)
        p = fill(bad, self.spec, os.path.join(self.tmp, "no.xlsx"))
        self.assertEqual(p.returncode, 1)
        self.assertIn("error", p.stdout.lower())

    def test_expenses_number_and_formula(self):
        ex = os.path.join(self.tmp, "ex2.json")
        extract_to(ex, os.path.join(FIX, "tables_sample.pdf"))
        out = os.path.join(self.tmp, "expenses.xlsx")
        p = fill(ex, os.path.join(FIX, "spec_expenses.json"), out)
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        wb = load_workbook(out)
        ws = wb["Expenses"]
        self.assertIsInstance(ws.cell(row=2, column=1).value, datetime)
        self.assertIsInstance(ws.cell(row=2, column=3).value, float)
        self.assertTrue(str(ws.cell(row=12, column=3).value).startswith("=SUM("))


if __name__ == "__main__":
    unittest.main()
