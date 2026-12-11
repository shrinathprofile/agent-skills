# Extraction recipes by PDF kind

Choose the recipe before running. `auto` handles most cases; force a recipe
when `auto` picks wrong or the user names the kind.

## Text PDF (has a text layer)

- Fields (labels like `Invoice Number:`, `Date:`, `Vendor:`) are captured
  automatically as `fields` with confidence `matched`.
- Tables: line-ruled tables are detected first; borderless text-aligned tables
  fall back to text-strategy detection. Label lines and single-cell rows are
  filtered out of tables — they belong to `fields`.
- Command: `python scripts/extract_pdf.py --input file.pdf --recipe auto --out extraction.json`
- Use when: invoices, statements, printed reports with selectable text.

## Tables-only PDF

- Same command; the spec uses `rows_from: "table"` and maps only table headers.
- If the table's real header row is not the first extracted row (e.g., a title
  line got grouped in), fix the recipe: force `--recipe tables` and re-check;
  if it still mis-groups, tell the user the layout is ambiguous rather than
  shifting headers programmatically.

## Scanned / image-only PDF

- No text layer → `degraded: true`. When Tesseract + pytesseract are available
  (preinstalled in M365), OCR runs and `notes` says so; locally it may be
  unavailable and the notes say that instead.
- OCR text quality is never assumed: numbers from OCR go through the same
  reconciliation gate, and a mismatch still refuses to finish silently.
- If OCR is unavailable and the user needs the data, say what is missing —
  do not fabricate field values from the file name or context.

## Forced recipes

- `--recipe text` skips table detection entirely (pure letter PDFs).
- `--recipe tables` skips nothing but signals intent when the user calls the
  document "a table".
- `--recipe scan` forces the OCR path on a mixed PDF where pages have little text.
