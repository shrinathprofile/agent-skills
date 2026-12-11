# How to run the evals

## Tier 1 — script checks (local, no LLM, seconds)

```bash
bash evals/script_evals/run_all.sh
```

Or point PYTHON at any interpreter that has pdfplumber, pypdf, openpyxl:

```bash
PYTHON=/path/to/python bash evals/script_evals/run_all.sh
```

12 checks across two files:

- `test_extract.py` — text invoice (fields, totals, table shape), tables-only
  PDF (10 rows), scanned PDF (degraded flag, never silent), corrupt PDF (exit 1),
  golden-JSON stability.
- `test_fill_excel.py` — spec followed exactly (headers, sort, types), the
  open-skill test (same PDF + different guidance → different workbook),
  totals mismatch refuses to write (exit 1) and `--allow-mismatch` records
  `ALLOWED_MISMATCH` in `_RunLog`, invalid spec exits 1 itemized, idempotence,
  corrupt extraction rejected, number/date/formula handling on the tables fixture.

These are merge-gate material: they run in CI with zero model calls.

## Tier 2 — agent-level evals (needs a coding agent)

`evals/evals.json` holds three prompts with assertions. Run them with the
skill attached, plus **baseline runs** without the skill (or against the
previous version), into a sibling workspace:

```
pdf-to-excel-workspace/iteration-1/eval-1/{with_skill,without_skill}/outputs/
```

Grade the assertions, aggregate pass rate + tokens + duration, review outputs
by eye (the qualitative half catches what assertions miss). Iterate on the
skill only from feedback; re-run all evals into `iteration-2/` with the
previous iteration as baseline. Eval artifacts stay OUT of the skill folder —
the shipped package never grows from testing.

## Regenerating fixtures

`../pdf-to-excel-workspace/make_fixtures.py` (dev tool, not shipped) rebuilds
the three sample PDFs. Golden JSONs in `assets/fixtures/expected/` are the
extraction contract — regenerate deliberately, review the diff, commit.
