"""Tier-1 evals for validate_spec.py — the brief gate."""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.abspath(os.path.join(HERE, ".."))
FIX = os.path.join(SKILL, "assets", "fixtures")
SCRIPT = os.path.join(SKILL, "scripts", "validate_spec.py")
_d = SKILL
VENV = ""
for _ in range(5):
    _c = os.path.join(_d, "pdf-to-excel-workspace", ".venv", "bin", "python")
    if os.path.exists(_c):
        VENV = _c
        break
    _d = os.path.dirname(_d)
PY = os.environ.get("PYTHON", VENV if VENV else sys.executable)


def run(spec):
    return subprocess.run([PY, SCRIPT, "--spec", spec], capture_output=True, text=True, timeout=60)


class TestValidateSpec(unittest.TestCase):

    def test_golden_passes(self):
        p = run(os.path.join(FIX, "golden_spec.json"))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("brief ok", p.stdout)

    def test_violation_itemized(self):
        p = run(os.path.join(FIX, "spec_violation.json"))
        self.assertEqual(p.returncode, 1)
        self.assertIn("invalid brief", p.stdout)
        self.assertIn("must be 2 to 5", p.stdout)
        self.assertIn("out of range", p.stdout)
        self.assertIn("missing measure", p.stdout)
        self.assertIn("not served by any page", p.stdout)

    def test_visual_without_sample_rejected(self):
        with open(os.path.join(FIX, "golden_spec.json"), encoding="utf-8") as f:
            spec = json.load(f)
        spec["pages"][0]["visuals"][0].pop("sample")
        bad = os.path.join(FIX, "_bad_sample.json")
        json.dump(spec, open(bad, "w"))
        p = run(bad)
        os.remove(bad)
        self.assertEqual(p.returncode, 1)
        self.assertIn("sample data missing", p.stdout)

    def test_unreadable_spec(self):
        bad = os.path.join(FIX, "_broken.json")
        open(bad, "w").write("{not json")
        p = run(bad)
        os.remove(bad)
        self.assertEqual(p.returncode, 1)
        self.assertIn("unreadable", p.stdout)


if __name__ == "__main__":
    unittest.main()
