#!/usr/bin/env python3
"""Fill an Excel workbook from PDF extraction JSON, following a mapping spec.

The spec IS the user's guidance, made mechanical: exact targets, types, sort,
totals, and reconciliation. Spec errors exit 1 with an itemized list before
anything is written. A totals mismatch against the source PDF exits 1 unless
--allow-mismatch (then it is recorded in the run log, never silent).
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime

try:
    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Font
except ImportError as e:
    print(f"error: missing dependency: {e}. openpyxl is preinstalled in M365.")
    sys.exit(1)

DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d.%m.%Y", "%Y/%m/%d", "%d-%b-%Y"]


def parse_number(v):
    if v is None:
        return None
    s = str(v).strip().replace(" ", "")
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    try:
        n = float(s.replace(",", "")) if ("," in s and "." in s) else \
            float(s.replace(".", "").replace(",", ".")) if ("," in s and "." not in s) else \
            float(s)
        return -n if neg else n
    except ValueError:
        return None


def parse_date(v):
    if v is None:
        return None
    s = str(v).strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def validate_spec(spec, extraction):
    """Return a list of itemized errors; empty list means the spec is usable."""
    errors = []
    rows_from = spec.get("rows_from", "table")
    if rows_from not in ("table", "fields"):
        errors.append(f"rows_from must be 'table' or 'fields', got {rows_from!r}")

    columns = spec.get("columns")
    if not columns or not isinstance(columns, list):
        errors.append("columns: must be a non-empty list of {target, source}")
        columns = []

    if rows_from == "table":
        if not extraction.get("tables"):
            errors.append("extraction has no tables to map from (rows_from=table)")
            sources = set()
        else:
            sources = set(extraction["tables"][0]["headers"])
    else:
        sources = set(extraction.get("fields", {}).keys())

    targets = set()
    for i, col in enumerate(columns):
        tgt, src = col.get("target"), col.get("source")
        if not tgt:
            errors.append(f"columns[{i}]: missing target")
        if tgt in targets:
            errors.append(f"columns[{i}]: duplicate target {tgt!r}")
        targets.add(tgt)
        src_name = src[6:] if isinstance(src, str) and src.startswith("field:") else src
        if rows_from == "table" and isinstance(src, str) and src.startswith("field:"):
            if src_name not in extraction.get("fields", {}):
                errors.append(f"columns[{i}]: field source {src!r} not found in extraction fields")
        elif src not in sources:
            errors.append(f"columns[{i}]: source {src!r} not found in "
                          f"{'table headers' if rows_from == 'table' else 'extraction fields'}")

    types = spec.get("types", {})
    for col in columns:
        if col.get("type"):
            types[col["target"]] = col["type"]  # column-level type wins
    for t in types:
        if t not in targets:
            errors.append(f"types: {t!r} is not a target column")
        if types[t] not in ("number", "date", "text"):
            errors.append(f"types: {t!r} has unknown type {types[t]!r}")

    sort = spec.get("sort")
    if sort:
        if sort.get("by") not in targets:
            errors.append(f"sort.by {sort.get('by')!r} is not a target column")
        if sort.get("order", "asc") not in ("asc", "desc"):
            errors.append(f"sort.order must be 'asc' or 'desc', got {sort.get('order')!r}")

    totals = spec.get("totals")
    if totals and totals.get("column") not in targets:
        errors.append(f"totals.column {totals.get('column')!r} is not a target column")

    rec = spec.get("reconcile")
    if rec:
        if rec.get("sum_column") not in targets:
            errors.append(f"reconcile.sum_column {rec.get('sum_column')!r} is not a target column")
        total_field = rec.get("against_total_field")
        if total_field not in extraction.get("totals", {}) and total_field not in extraction.get("fields", {}):
            errors.append(f"reconcile.against_total_field {total_field!r} not found in extraction totals/fields")
        if rec.get("tolerance") is not None and not isinstance(rec.get("tolerance"), (int, float)):
            errors.append("reconcile.tolerance must be a number")

    return errors


def build_rows(spec, extraction):
    rows_from = spec.get("rows_from", "table")
    types = spec.get("types", {})
    out = []
    if rows_from == "table":
        headers = extraction["tables"][0]["headers"]
        for raw in extraction["tables"][0]["rows"]:
            row = dict(zip(headers, raw))
            out.append(row)
    else:
        out.append({k: v["value"] for k, v in extraction["fields"].items()})

    mapped = []
    for row in out:
        mrow = {}
        for col in spec["columns"]:
            src = col["source"]
            if rows_from == "table" and src.startswith("field:"):
                v = extraction["fields"].get(src[6:], {}).get("value")
            else:
                v = row.get(src)
            tname = col["target"]
            ttype = col.get("type") or types.get(tname, "text")
            if ttype == "number":
                pv = parse_number(v)
                v = pv if pv is not None else v
            elif ttype == "date":
                pv = parse_date(v)
                v = pv if pv is not None else v
            mrow[tname] = v
        mapped.append(mrow)

    sort = spec.get("sort")
    if sort:
        key, order = sort["by"], sort.get("order", "asc")
        mapped.sort(key=lambda r: (r.get(key) is None, r.get(key)), reverse=(order == "desc"))
    return mapped


def write_workbook(spec, rows, extraction, args):
    sheet_name = spec.get("sheet", "Extracted")
    types = spec.get("types", {})
    for col in spec["columns"]:
        if col.get("type"):
            types[col["target"]] = col["type"]
    if args.template:
        wb = load_workbook(args.template)
        ws = wb[sheet_name] if sheet_name in wb.sheetnames else wb.create_sheet(sheet_name)
    else:
        wb = Workbook()
        ws = wb.active
        ws.title = sheet_name

    # ponytail: template mode writes at A1 overwriting existing cells; per-row
    # append below existing data if the sheet is pre-populated — add when needed
    start = 1 if ws.max_row == 1 and ws["A1"].value is None else ws.max_row + 2

    targets = [c["target"] for c in spec["columns"]]
    for j, t in enumerate(targets, start=1):
        ws.cell(row=start, column=j, value=t).font = Font(bold=True)

    for i, row in enumerate(rows, start=start + 1):
        for j, t in enumerate(targets, start=1):
            cell = ws.cell(row=i, column=j, value=row.get(t))
            ttype = types.get(t, "text")
            if ttype == "number" and isinstance(row.get(t), float):
                cell.number_format = "#,##0.00"
            elif ttype == "date" and isinstance(row.get(t), (datetime,)):
                cell.number_format = "yyyy-mm-dd"

    allow_mismatch = getattr(args, "allow_mismatch", False)
    recon_status = "n/a"
    last_data_row = start + len(rows)

    # totals row: a live =SUM formula so the sheet recalculates when edited
    totals = spec.get("totals")
    if totals:
        col_idx = targets.index(totals["column"]) + 1
        trow = last_data_row + 1
        label_cell = ws.cell(row=trow, column=col_idx - 1, value=totals.get("label", "Total"))
        label_cell.font = Font(bold=True)
        fcell = ws.cell(row=trow, column=col_idx,
                        value=f"=SUM({ws.cell(row=start + 1, column=col_idx).coordinate}:"
                              f"{ws.cell(row=last_data_row, column=col_idx).coordinate})")
        fcell.number_format = "#,##0.00"

    # reconciliation: computed sum vs the source document's claimed total (trust boundary)
    rec = spec.get("reconcile")
    if rec:
        sum_col = rec["sum_column"]
        computed = round(sum(r.get(sum_col) or 0 for r in rows if isinstance(r.get(sum_col), (int, float))), 2)
        total_field = rec["against_total_field"]
        claimed = extraction["totals"].get(total_field)
        if claimed is None:
            claimed = parse_number(extraction["fields"].get(total_field, {}).get("value"))
        tol = rec.get("tolerance", 0.01)
        if claimed is None:
            recon_status = "no_claimed_total"
            print(f"WARNING: reconciliation field {total_field!r} has no numeric value in extraction")
        elif abs(computed - claimed) > tol:
            if not allow_mismatch:
                print(f"ERROR: totals mismatch — mapped sum {computed:.2f} vs document {claimed:.2f} "
                      f"(delta {computed - claimed:+.2f}, tolerance {tol}). Refusing to finish silently; "
                      f"re-run with --allow-mismatch to write anyway.")
                sys.exit(1)
            recon_status = f"ALLOWED_MISMATCH (mapped {computed:.2f} vs document {claimed:.2f})"
        else:
            recon_status = f"ok (sum {computed:.2f} == {claimed:.2f})"

    log = wb.create_sheet("_RunLog")
    log.append(["when", "spec_sha256", "source", "rows", "reconciliation"])
    log.append([datetime.now().isoformat(timespec="seconds"),
                hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:12],
                extraction.get("file", "?"), len(rows), recon_status])

    wb.save(args.out)
    if spec.get("totals"):
        print("note: formula cells written (=SUM) — openpyxl stores no cached values; "
              "recalculate via LibreOffice before machine-reading the workbook")
    return recon_status


def main():
    ap = argparse.ArgumentParser(description="Fill an Excel workbook from extraction JSON following a mapping spec.")
    ap.add_argument("--extraction", required=True, help="extraction JSON from extract_pdf.py")
    ap.add_argument("--spec", required=True, help="mapping-spec.json (the user's guidance, made mechanical)")
    ap.add_argument("--out", required=True, help="output .xlsx path")
    ap.add_argument("--template", help="optional workbook to fill instead of creating new")
    ap.add_argument("--allow-mismatch", action="store_true",
                    help="write the workbook even when totals reconciliation fails (recorded in _RunLog)")
    args = ap.parse_args()

    with open(args.extraction, encoding="utf-8") as f:
        extraction = json.load(f)
    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)

    if "error" in extraction:
        print(f"error: extraction contains an error: {extraction['error']}")
        sys.exit(1)

    errors = validate_spec(spec, extraction)
    if errors:
        print("ERROR: invalid spec — nothing written. Fix the following:")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)

    rows = build_rows(spec, extraction)
    recon = write_workbook(spec, rows, extraction, args)
    print(f"wrote {args.out}: {len(rows)} rows, reconciliation {recon}")


if __name__ == "__main__":
    main()
