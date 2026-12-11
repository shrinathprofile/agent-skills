#!/usr/bin/env python3
"""Extract structured data from a PDF into JSON.

Black-box contract: run with --help first. Output is a JSON document with
fields, tables, totals, and per-item confidence. A document with no text
layer is flagged degraded (OCR attempted when Tesseract is available);
a corrupt file prints {"error": ...} and exits 1 — never a silent empty result.
"""
import argparse
import json
import re
import sys

try:
    import pdfplumber
    from pypdf import PdfReader
except ImportError as e:
    print(json.dumps({"error": f"missing dependency: {e}. pdfplumber and pypdf are preinstalled in M365; install locally with pip."}))
    sys.exit(1)

LABEL_RE = re.compile(r"^\s*([A-Za-z][A-Za-z /]{2,40}?)\s*:\s*(.+?)\s*$", re.M)
NUM_RE = re.compile(r"[-+]?\d[\d,\.]*")


def to_number(text):
    """Parse '1,240.00' / '1240,00' style numbers; None when not numeric."""
    m = NUM_RE.search(text)
    if not m:
        return None
    raw = m.group(0)
    if "," in raw and "." in raw:
        raw = raw.replace(",", "") if raw.rfind(".") > raw.rfind(",") else raw.replace(".", "").replace(",", ".")
    elif "," in raw and "." not in raw:
        # ponytail: assumes decimal comma (EU); flip if org uses thousands commas
        raw = raw.replace(",", ".")
    try:
        return float(raw)
    except ValueError:
        return None


def keyify(label):
    k = label.strip().lower()
    k = re.sub(r"[^a-z0-9]+", "_", k).strip("_")
    return k


def ocr_available():
    """OCR stack: pytesseract + tesseract binary + pymupdf for rendering.
    All three are in the M365 preinstalled inventory (pytesseract, Tesseract,
    pymupdf); locally any missing piece just keeps the degraded flag honest."""
    try:
        import pytesseract  # noqa: F401
        import fitz  # PyMuPDF, noqa: F401
        import shutil
        return shutil.which("tesseract") is not None
    except ImportError:
        return False


def ocr_pages(paths):
    import pytesseract
    import fitz
    from PIL import Image  # noqa: F401 (pytesseract accepts PIL images)
    texts = []
    for p in paths:
        doc = fitz.open(p)
        page_texts = []
        for page in doc:
            pix = page.get_pixmap(dpi=200)
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            page_texts.append(pytesseract.image_to_string(img))
        texts.append("\n".join(page_texts))
    return texts


def extract(path, recipe):
    notes = []
    reader = PdfReader(path)
    page_texts = [(page.extract_text() or "") for page in reader.pages]
    total_text = "".join(page_texts).strip()

    degraded = False
    if len(total_text) < 20:
        degraded = True
        if recipe in ("auto", "scan"):
            if ocr_available():
                page_texts = ocr_pages([path])
                total_text = "".join(page_texts).strip()
                notes.append("OCR applied (pytesseract)")
            else:
                notes.append("no text layer and OCR unavailable (tesseract/pytesseract missing) — fields limited to layout tables")
        else:
            notes.append("no text layer; recipe forced without OCR")

    fields = {}
    for pno, text in enumerate(page_texts, start=1):
        for m in LABEL_RE.finditer(text):
            key = keyify(m.group(1))
            if key and key not in fields:
                fields[key] = {"value": m.group(2).strip(), "confidence": "matched", "page": pno}

    totals = {}
    for key, item in fields.items():
        if "total" in key or key in ("amount", "sum"):
            num = to_number(item["value"])
            if num is not None:
                totals[key] = num

    tables = []
    if recipe in ("auto", "tables") and not (recipe == "auto" and degraded and "OCR" not in " ".join(notes)):
        with pdfplumber.open(path) as pdf:
            for pno, page in enumerate(pdf.pages, start=1):
                found = page.extract_tables()  # line-based: ruled tables
                if not found:
                    # text-aligned tables without borders: column positions from words
                    found = page.extract_tables({
                        "vertical_strategy": "text", "horizontal_strategy": "text",
                        "snap_tolerance": 4, "join_tolerance": 4,
                    })
                for t in found:
                    rows = [[("" if cell is None else str(cell).strip()) for cell in r] for r in t]
                    # drop junk rows the text strategy sweeps in: label lines ("Total: 12"),
                    # single-cell rows ("INVOICE"), and empty padding rows
                    cleaned = []
                    for r in rows:
                        nonempty = [c for c in r if c]
                        if len(nonempty) <= 1:
                            continue
                        if any(LABEL_RE.search(c) for c in r):
                            continue
                        cleaned.append(r)
                    if len(cleaned) >= 2:
                        tables.append({"page": pno, "headers": cleaned[0], "rows": cleaned[1:], "confidence": "matched"})

    if degraded and not tables and not fields:
        notes.append("nothing extractable: no text layer, no tables — needs OCR or a better source")

    return {
        "file": path,
        "recipe": recipe,
        "pages": len(reader.pages),
        "degraded": degraded,
        "fields": fields,
        "totals": totals,
        "tables": tables,
        "notes": notes,
    }


def main():
    ap = argparse.ArgumentParser(description="Extract structured data from a PDF into JSON.")
    ap.add_argument("--input", required=True, help="path to the PDF")
    ap.add_argument("--recipe", default="auto", choices=["auto", "text", "tables", "scan"],
                    help="extraction recipe (default: auto)")
    ap.add_argument("--out", help="write JSON here (default: stdout)")
    args = ap.parse_args()

    try:
        result = extract(args.input, args.recipe)
    except Exception as e:  # corrupt / encrypted / not a PDF
        print(json.dumps({"error": f"could not read {args.input}: {type(e).__name__}: {e}"}))
        sys.exit(1)

    payload = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(payload)
        print(f"extracted -> {args.out} (degraded={result['degraded']}, fields={len(result['fields'])}, tables={len(result['tables'])})")
    else:
        print(payload)
    sys.exit(0)


if __name__ == "__main__":
    main()
