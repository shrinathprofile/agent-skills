"""Tier-1 evals for generate_preview.py + validate_design.py — deterministic build, design gate."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.abspath(os.path.join(HERE, ".."))
FIX = os.path.join(SKILL, "assets", "fixtures")
GEN = os.path.join(SKILL, "scripts", "generate_preview.py")
DES = os.path.join(SKILL, "scripts", "validate_design.py")
SPEC = os.path.join(FIX, "golden_spec.json")
VIOL = os.path.join(FIX, "spec_violation.json")
THEME = os.path.join(FIX, "org-theme-placeholder.json")
_d = SKILL
VENV = ""
for _ in range(5):
    _c = os.path.join(_d, "pdf-to-excel-workspace", ".venv", "bin", "python")
    if os.path.exists(_c):
        VENV = _c
        break
    _d = os.path.dirname(_d)
PY = os.environ.get("PYTHON", VENV if VENV else sys.executable)


def gen(spec, out):
    return subprocess.run([PY, GEN, "--spec", spec, "--theme", THEME, "--out", out],
                          capture_output=True, text=True, timeout=60)


def design(html, spec):
    return subprocess.run([PY, DES, "--html", html, "--spec", spec, "--theme", THEME],
                          capture_output=True, text=True, timeout=60)


class TestGenerateAndDesign(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_deterministic_byte_identical(self):
        a, b = os.path.join(self.tmp, "a.html"), os.path.join(self.tmp, "b.html")
        self.assertEqual(gen(SPEC, a).returncode, 0)
        self.assertEqual(gen(SPEC, b).returncode, 0)
        self.assertEqual(open(a, "rb").read(), open(b, "rb").read())

    def test_design_passes_on_golden(self):
        out = os.path.join(self.tmp, "wire.html")
        gen(SPEC, out)
        p = design(out, SPEC)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("design ok", p.stdout)

    def test_stray_color_rejected(self):
        out = os.path.join(self.tmp, "wire.html")
        gen(SPEC, out)
        html_doc = open(out, encoding="utf-8").read()
        html_doc = html_doc.replace("class=\"kpi-value\"", "style=\"color:#ff00aa\" class=\"kpi-value\"", 1)
        bad = os.path.join(self.tmp, "stray.html")
        open(bad, "w", encoding="utf-8").write(html_doc)
        p = design(bad, SPEC)
        self.assertEqual(p.returncode, 1)
        self.assertIn("not from the theme tokens", p.stdout)
        self.assertIn("#ff00aa", p.stdout)

    def test_unserved_question_rejected(self):
        p = design(self._render_any(), VIOL)
        self.assertEqual(p.returncode, 1)
        self.assertIn("not served by any rendered page", p.stdout)

    def test_accent_discipline_enforced(self):
        out = os.path.join(self.tmp, "wire.html")
        gen(SPEC, out)
        html_doc = open(out, encoding="utf-8").read()
        # inject a second focus KPI into page 0
        html_doc = html_doc.replace('class="kpi"', 'class="kpi focus"', 1)
        bad = os.path.join(self.tmp, "two-focus.html")
        open(bad, "w", encoding="utf-8").write(html_doc)
        p = design(bad, SPEC)
        self.assertEqual(p.returncode, 1)
        self.assertIn("one focus measure per page", p.stdout)

    def test_contrast_rejects_bad_theme(self):
        bad_theme = os.path.join(self.tmp, "bad-theme.json")
        json.dump({"dataColors": ["#cccccc"], "background": "#FFFFFF", "foreground": "#cccccc"},
                  open(bad_theme, "w"))
        out = os.path.join(self.tmp, "w2.html")
        subprocess.run([PY, GEN, "--spec", SPEC, "--theme", bad_theme, "--out", out],
                       capture_output=True, text=True, timeout=60)
        p = subprocess.run([PY, DES, "--html", out, "--spec", SPEC, "--theme", bad_theme],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 1)
        self.assertIn("below 4.5:1", p.stdout)
        self.assertIn("fix the theme tokens", p.stdout)

    def _render_any(self):
        out = os.path.join(self.tmp, "viol.html")
        gen(VIOL, out)
        return out


if __name__ == "__main__":
    unittest.main()
