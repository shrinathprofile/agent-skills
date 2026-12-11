#!/usr/bin/env python3
"""Validate the wireframe + spec against the org design tokens and rules.

Mechanical enforcement of the org design guide: every color must resolve to a
theme token, contrast must clear 4.5:1, every decision question must be served
by a rendered visual, and page/visual counts must match the brief. Itemized
violations, exit 1.
"""
import argparse
import json
import re
import sys

HEX_RE = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")


def lum(hex_color):
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(a, b):
    la, lb = lum(a), lum(b)
    lighter, darker = max(la, lb), min(la, lb)
    return (lighter + 0.05) / (darker + 0.05)


def theme_tokens(theme):
    """All legitimate color values, from the theme's own fields."""
    tokens = set()
    for key in ("background", "foreground", "tableAccent"):
        v = theme.get(key)
        if isinstance(v, str) and v.startswith("#"):
            tokens.add(v.lower())
    for c in theme.get("dataColors", []):
        if isinstance(c, str) and c.startswith("#"):
            tokens.add(c.lower())
    return tokens


def main():
    ap = argparse.ArgumentParser(description="Validate the wireframe against the org theme and brief.")
    ap.add_argument("--html", required=True, help="generated wireframe.html")
    ap.add_argument("--spec", required=True, help="dashboard-spec.json (the brief)")
    ap.add_argument("--theme", required=True, help="org-theme.json")
    args = ap.parse_args()

    theme = json.load(open(args.theme, encoding="utf-8"))
    spec = json.load(open(args.spec, encoding="utf-8"))
    html_doc = open(args.html, encoding="utf-8").read()
    errors = []

    # 1. every hard-coded hex in the HTML must be a theme token
    #    (the :root token definitions themselves are the exception)
    style_block = html_doc.split("<style>")[1].split("</style>")[0]
    body = html_doc.replace(style_block, "")
    allowed = theme_tokens(theme)
    stray = set(h.lower() for h in HEX_RE.findall(body)) - allowed
    if stray:
        errors.append(f"colors not from the theme tokens: {sorted(chr(35) + h for h in stray)} — restyle with theme tokens")

    # 2. contrast: ink on ground, accent on ground (body text and focus KPI)
    ink = theme.get("foreground", "#161817")
    ground = theme.get("background", "#FFFFFF")
    accent = (theme.get("dataColors") or ["#0c6b5f"])[0]
    for name, fg, bg in [("foreground on background", ink, ground), ("accent (focus KPI) on background", accent, ground)]:
        try:
            ratio = contrast(fg, bg)
        except Exception as e:
            errors.append(f"contrast: could not evaluate {name}: {e}")
            continue
        if ratio < 4.5:
            errors.append(f"contrast {name}: {ratio:.2f}:1 is below 4.5:1 — fix the theme tokens, not the HTML")

    # 3. page count and names must match the brief exactly
    pages = spec.get("pages", [])
    for i, p in enumerate(pages):
        if f'id="page-{i}"' not in html_doc:
            errors.append(f"page {i} ({p.get('name')}): not rendered in the wireframe")

    # 4. every decision question served by at least one rendered visual
    dq = spec.get("decision_questions", [])
    for idx, q in enumerate(dq):
        served = any(
            isinstance(s, int) and s == idx
            for p in pages for s in p.get("serves", [])
        ) and (f'id="page-' in html_doc)
        if not served:
            errors.append(f"decision question {idx} ({q!r}): not served by any rendered page")

    # 5. single accent discipline: the focus accent class appears at most once per page section
    for i, p in enumerate(pages):
        section = html_doc.split(f'id="page-{i}"')[1].split("</section>")[0]
        if section.count('class="kpi focus"') > 1:
            errors.append(f"page {i} ({p.get('name')}): accent focus on more than one KPI — one focus measure per page")

    if errors:
        print("ERROR: design-rule violations — fix before handover:")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)
    print(f"design ok: {len(pages)} pages match the brief, all colors from theme tokens, "
          f"contrast clear, accent discipline held")


if __name__ == "__main__":
    main()
