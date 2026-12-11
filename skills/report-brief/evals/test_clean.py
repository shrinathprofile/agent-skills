"""Tier-1 evals for clean_transcript.py — parsing contract, no LLM."""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.abspath(os.path.join(HERE, ".."))
FIX = os.path.join(SKILL, "assets", "fixtures")
SCRIPT = os.path.join(SKILL, "scripts", "clean_transcript.py")
_d = SKILL
VENV = ""
for _ in range(5):
    _c = os.path.join(_d, "pdf-to-excel-workspace", ".venv", "bin", "python")
    if os.path.exists(_c):
        VENV = _c
        break
    _d = os.path.dirname(_d)
PY = os.environ.get("PYTHON", VENV if VENV else sys.executable)


def run(args):
    return subprocess.run([PY, SCRIPT] + args, capture_output=True, text=True, timeout=60)


class TestClean(unittest.TestCase):

    def test_vtt_speakers_and_turns(self):
        p = run(["--input", os.path.join(FIX, "transcript_teams_vtt.txt")])
        self.assertEqual(p.returncode, 0, p.stderr)
        d = json.loads(p.stdout)
        self.assertEqual(d["format"], "vtt")
        self.assertEqual(d["stats"]["turns"], 8)
        self.assertEqual(set(d["speakers"]), {"Shrini", "Priya", "Marcus"})
        self.assertEqual(d["turns"][0]["speaker"], "Shrini")
        self.assertIn("monthly sales versus target", d["turns"][1]["text"])

    def test_docx_recap_shape(self):
        p = run(["--input", os.path.join(FIX, "transcript_teams_recap.docx")])
        self.assertEqual(p.returncode, 0, p.stderr)
        d = json.loads(p.stdout)
        self.assertEqual(d["format"], "docx")
        self.assertEqual(d["stats"]["turns"], 5)
        self.assertEqual(set(d["speakers"]), {"Shrini", "Priya", "Marcus"})
        self.assertIn("SalesDW model", d["turns"][3]["text"])

    def test_pasted_text(self):
        p = run(["--input", os.path.join(FIX, "transcript_pasted.txt")])
        self.assertEqual(p.returncode, 0, p.stderr)
        d = json.loads(p.stdout)
        self.assertEqual(d["format"], "text")
        self.assertEqual(d["stats"]["turns"], 3)
        self.assertEqual(d["turns"][2]["speaker"], "Marcus")

    def test_pasted_text_arg(self):
        p = run(["--text", "Priya: Send the region hierarchy by Friday."])
        self.assertEqual(p.returncode, 0, p.stderr)
        d = json.loads(p.stdout)
        self.assertEqual(d["turns"][0]["speaker"], "Priya")

    def test_unattributed_last_turn_is_honest(self):
        p = run(["--text", "Someone said something without a name prefix."])
        self.assertEqual(p.returncode, 0, p.stderr)
        d = json.loads(p.stdout)
        self.assertIsNone(d["turns"][0]["speaker"])

    def test_empty_input_errors(self):
        empty = os.path.join(FIX, "_empty.txt")
        open(empty, "w").write("")
        p = run(["--input", empty])
        os.remove(empty)
        self.assertEqual(p.returncode, 1)
        self.assertIn("error", json.loads(p.stdout))


if __name__ == "__main__":
    unittest.main()
