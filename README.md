# agent-skills

Reusable agent skills built for [Agent Skills](https://agentskills.io)-compatible
runners (Claude Code, M365 Copilot Agent Builder) with local eval harnesses.

## Skills

| Skill | What it does | Evals |
| --- | --- | --- |
| [`skills/pdf-to-excel`](skills/pdf-to-excel/) | Extract structured data from PDFs (text, tables, scanned/OCR) and fill an Excel workbook following the user's explicit mapping guidance — captured as a validated `mapping-spec.json`, applied mechanically | 12 script checks, no LLM needed — `bash skills/pdf-to-excel/evals/script_evals/run_all.sh` |

## Running the evals

```bash
bash skills/pdf-to-excel/evals/script_evals/run_all.sh
# PYTHON=/path/to/python bash ... to override the interpreter
```

Agent-level evals (prompts + assertions + baseline runs) live in
`skills/pdf-to-excel/evals/evals.json` — see that skill's `evals/RUNBOOK.md`.

## Using a skill in Microsoft 365 Agent Builder

1. Zip the skill folder with `SKILL.md` at the zip root (no enclosing folder).
2. Upload in Agent Builder → Configure → Skills → Add.
3. Scripts run sandboxed: no network, no package installs — these skills only
   use packages from the M365 preinstalled inventory (`pdfplumber`, `pypdf`,
   `openpyxl`, `pytesseract`, `PyMuPDF`).

## Structure conventions

- `SKILL.md` — operating loop + routing; depth lives in `references/`
- `scripts/` — deterministic mechanics, called as black boxes (`--help` first)
- `assets/fixtures/` — sample inputs + golden JSON that the evals assert against
- `evals/` — script-level checks (Tier 1) and agent-level evals (Tier 2)
