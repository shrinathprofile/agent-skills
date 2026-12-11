---
name: pdf-to-excel
description: Extract structured data from PDFs (text, tables, or scanned) and fill it into Excel workbooks following the user's explicit guidance. Use when the user wants to "extract from a PDF into Excel", "fill the tracker from these invoices/statements", "convert PDF line items to a spreadsheet", or pipeline PDF data into a workbook. The user's mapping guidance is captured as a mapping spec and applied mechanically — same PDF plus different guidance produces different workbooks. Do NOT use for Excel-only tasks with no PDF input (just edit the workbook), PDF-only tasks with no Excel output (just extract), or anything needing data from the internet — skill scripts have no network in M365.
---

# PDF to Excel: extract, structure, fill

Turn PDFs into filled workbooks deterministically. The user's guidance becomes a
**mapping spec**; scripts do the extraction, the math, and the writing. You
judge ambiguity, never cells.

| Task | Approach |
|---|---|
| Text PDF with fields + a line-item table | `extract_pdf.py --recipe auto` → spec → `fill_excel.py` |
| Tables-only PDF (lists, logs) | same, `rows_from: "table"` |
| Scanned / image-only PDF | `--recipe scan` — OCR when available; a degraded flag means tell the user, never guess |
| User gives mapping guidance | merge it into `mapping-spec.json`, validate, run |
| User gives no guidance | extract first, propose a spec from the PDF's structure, confirm before filling |

> Script paths are relative to this skill's directory. Run scripts with `--help`
> first; they are black boxes — do not read them into context.

## The spec contract (this is what makes the skill adaptive)

Every run is driven by a `mapping-spec.json`:

```json
{
  "rows_from": "table",
  "sheet": "Extracted",
  "columns": [
    {"target": "Invoice No", "source": "field:invoice_number"},
    {"target": "Date", "source": "Date", "type": "date"},
    {"target": "Amount", "source": "Amount", "type": "number"}
  ],
  "sort": {"by": "Amount", "order": "desc"},
  "totals": {"column": "Amount", "label": "Total"},
  "reconcile": {"sum_column": "Amount", "against_total_field": "total", "tolerance": 0.01}
}
```

- `source` names a table header (or `field:<name>` for a document-level field);
  `type` is `number`, `date`, or `text` (column-level type wins over a `types` map).
- User changes their mind → edit the spec and re-run: same PDF, different
  workbook, reproducible from the spec alone.
- Guidance is partial → fill what is known and ask **only** the gaps: target
  columns, rename rules, totals check on/off, blank workbook vs template.
  Never guess a mapping the user did not state.

`fill_excel.py` validates the spec before writing anything and exits 1 with an
itemized list on invalid specs. A totals mismatch against the source document
(the mapped sum vs the PDF's own claimed total) also exits 1 — re-run only with
`--allow-mismatch`, which records `ALLOWED_MISMATCH` in the run log. Never pass
that flag without telling the user.

## Pipeline

1. **Establish the spec** (contract above), then `validate_spec` happens inside `fill_excel.py`.
2. **Extract**: `python scripts/extract_pdf.py --input <pdf> --recipe auto --out extraction.json`.
   Read `references/doc-types.md` to choose a recipe when `auto` is unsure.
3. **Fill**: `python scripts/fill_excel.py --extraction extraction.json --spec mapping-spec.json --out tracker.xlsx`.
4. **Interpret**: read the output summary + `references/interpretation.md`; anything
   `unclear` goes to an open-questions list for the user — it is never invented.
5. **Report**: reconciled figures, what was flagged, what needs their answer.

## Requirements for every output

- **Follow the spec literally.** Exact sheet name, exact target headers. A
  redesign that produces something else fails, however elegant.
- **Real cells, not strings.** Dates written as date cells with `yyyy-mm-dd`
  format; numbers as numbers with `#,##0.00` (a date written as text shows as
  `45337` in Excel).
- **Totals are `=SUM()` formulas**, not hardcoded results, so the sheet recalculates.
- **Document every assumption** where the reader will see it — the `_RunLog`
  sheet records the spec hash, row count, reconciliation status, and timestamp.
- **Never ship a silent mismatch.** Reconciliation failures exit 1; `--allow-mismatch`
  is a user decision, recorded in the log.

## Footguns (openpyxl)

- openpyxl writes formulas with **no cached values** — anything reading the file
  with `data_only=True` (pandas, previewers) sees `None` until the workbook is
  recalculated in LibreOffice/Excel. `fill_excel.py` prints a reminder whenever
  it writes formulas.
- **Two loads to read a model:** `data_only=True` yields cached values without
  formulas; the default yields formula strings without values.
- **`data_only=True` is destructive on save** — saving that workbook replaces
  every formula with a literal, permanently.
- **Merged cells:** write the top-left anchor only; the rest are read-only `MergedCell`.
- **`.xlsm` loses macros** unless `load_workbook(..., keep_vba=True)`.
- Extraction from untrusted PDFs: `extract_pdf.py` only reads — never unpack
  PDF-adjacent archives with `unzip` (symlink risk); use `zipfile` in Python.

## Verify the output

Write 2–3 rows, check them, then commit the rest:

1. Load the workbook back (`load_workbook`, default mode) and confirm headers
   match the spec targets exactly.
2. Spot-check two cells against the extraction JSON (one date, one amount).
3. Confirm `_RunLog` says reconciliation `ok`. A mismatch you explain away is
   still a mismatch — surface it.

## Verify this skill itself

`bash evals/script_evals/run_all.sh` — 12 script-level checks, no LLM needed
(see `evals/RUNBOOK.md`). If you change a script or a spec fixture, run it.

## Reference map

```yaml
references/doc-types.md:      extraction recipes per PDF kind + when to force --recipe
references/interpretation.md: confidence tiers, what gets asked vs flagged
scripts/extract_pdf.py:       PDF -> extraction JSON (fields, tables, totals, confidence)
scripts/fill_excel.py:        spec validation + mapping + workbook writing + reconciliation
assets/fixtures/:             sample PDFs, golden JSON, example specs
evals/:                       script-level checks (local) + agent-level evals.json
```
