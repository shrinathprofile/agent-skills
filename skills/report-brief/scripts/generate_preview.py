#!/usr/bin/env python3
"""Generate a deterministic HTML wireframe from a dashboard-spec + org theme.

Same spec + same theme = byte-identical HTML (no timestamps, no randomness) so
evals can hold golden files and reviews diff cleanly. Every color comes from
the theme tokens — the wireframe never invents styling. Sample data comes from
the spec, never invented.
"""
import argparse
import html
import json
import sys


def esc(s):
    return html.escape(str(s), quote=True)


def css_vars(theme):
    colors = {
        "--accent": theme.get("dataColors", ["#0c6b5f"])[0],
        "--ink": theme.get("foreground", "#161817"),
        "--ground": theme.get("background", "#FFFFFF"),
        "--surface": "#FFFFFF",
    }
    # tone step for surfaces: derive from ground by mixing toward ink 4%
    g = theme.get("background", "#FFFFFF")
    i = theme.get("foreground", "#161817")
    try:
        gr, gg, gb = int(g[1:3], 16), int(g[3:5], 16), int(g[5:7], 16)
        ir, ig, ib = int(i[1:3], 16), int(i[3:5], 16), int(i[5:7], 16)
        mix = lambda a, b: round(a * 0.96 + b * 0.04)
        colors["--raised"] = "#%02x%02x%02x" % (mix(gr, ir), mix(gg, ig), mix(gb, ib))
    except Exception:
        colors["--raised"] = "#F0F2F1"
    return colors


def css_vars_block(theme):
    return "\n".join(f"    {k}: {esc(v)};" for k, v in css_vars(theme).items())


def max_val(d):
    return max(v for v in d.values() if isinstance(v, (int, float))) or 1


def render_visual(v, accent_used):
    t = v["type"]
    if t == "kpi":
        delta = f'<span class="delta">{esc(v["delta"])}</span>' if v.get("delta") else ""
        accent_cls = " focus" if not accent_used[0] else ""
        accent_used[0] = True
        return f'<div class="kpi{accent_cls}"><div class="kpi-label">{esc(v["label"])}</div>' \
               f'<div class="kpi-value">{esc(v["sample"])}</div>{delta}</div>'
    if t in ("bar", "line"):
        title = esc(v.get("title") or v["measure"])
        if t == "bar":
            mx = max_val(v["sample"])
            rows = "".join(
                f'<div class="brow"><span class="blabel">{esc(k)}</span>'
                f'<span class="btrack"><span class="bfill" style="width:{round(val / mx * 100)}%"></span></span>'
                f'<span class="bval num">{esc(val)}</span></div>'
                for k, val in v["sample"].items())
            return f'<div class="visual"><h4>{title}</h4>{rows}</div>'
        # line: svg polyline from series
        pts = list(v["sample"].items())
        mx = max_val(v["sample"])
        w, hstep, hgt = 560, 560 // max(len(pts) - 1, 1), 120
        coords = [(round(i * hstep), round(hgt - (val / mx) * (hgt - 12))) for i, (_, val) in enumerate(pts)]
        poly = " ".join(f"{x},{y}" for x, y in coords)
        labels = "".join(f'<text x="{x}" y="{hgt + 16}" class="tick">{esc(k)}</text>' for (x, _), (k, _) in zip(coords, pts))
        return (f'<div class="visual"><h4>{title}</h4>'
                f'<svg viewBox="0 0 {w} {hgt + 24}" role="img" aria-label="{title}">'
                f'<polyline points="{poly}" fill="none" stroke="var(--accent)" stroke-width="2"/>'
                f'{labels}</svg></div>')
    if t == "donut":
        total = sum(v["sample"].values()) or 1
        # deterministic slices: accent on the first (focus) slice, tone steps after
        segs, start = [], 0.0
        colors = ["var(--accent)", "var(--raised)", "color-mix(in srgb, var(--ink) 35%, var(--surface))",
                  "color-mix(in srgb, var(--ink) 12%, var(--surface))"]
        for i, (k, val) in enumerate(v["sample"].items()):
            frac = val / total
            end = start + frac
            segs.append(f"{colors[i % len(colors)]} {start * 360:.1f}deg {end * 360:.1f}deg")
            start = end
        legend = "".join(f'<span class="lg"><span class="dot"></span>{esc(k)}</span>' for k in v["sample"])
        return (f'<div class="visual"><h4>{esc(v.get("title") or v["measure"])}</h4>'
                f'<div class="donut" style="background:conic-gradient({", ".join(segs)})">'
                f'<div class="hole"><span class="num">{esc(total)}</span></div></div>'
                f'<div class="legend">{legend}</div></div>')
    if t == "table":
        head = "".join(f"<th>{esc(c)}</th>" for c in v["columns"])
        body = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in v["sample_rows"])
        return (f'<div class="visual"><h4>{esc(v.get("title") or "Detail")}</h4>'
                f'<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')
    return ""


def render_page(p, idx, spec):
    accent_used = [False]
    visuals = "".join(render_visual(v, accent_used) for v in p.get("visuals", []))
    serves = ", ".join(esc(spec["decision_questions"][s]) for s in p.get("serves", [])
                       if isinstance(s, int) and 0 <= s < len(spec["decision_questions"]))
    return (f'<section class="page" id="page-{idx}">'
            f'<h2>{esc(p["name"])}</h2>'
            f'<p class="intent">{esc(p["intent"])}</p>'
            f'<p class="serves">Answers: {serves}</p>'
            f'<div class="vgrid">{visuals}</div></section>')


def render(spec, theme):
    pages = "".join(render_page(p, i, spec) for i, p in enumerate(spec.get("pages", [])))
    oq = spec.get("open_questions") or []
    oq_html = ""
    if oq:
        items = "".join(f"<li>{esc(q)}</li>" for q in oq)
        oq_html = f'<section class="openq"><h2>Open questions</h2><ul>{items}</ul></section>'
    vars_block = css_vars_block(theme)
    title = esc(spec.get("title", "Wireframe"))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — wireframe</title>
<style>
  :root {{
{vars_block}
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--ground); color: var(--ink);
         font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; font-size: 15px; }}
  .wrap {{ max-width: 1080px; margin: 0 auto; padding: 32px 24px 80px; }}
  h1 {{ font-size: 24px; font-weight: 600; letter-spacing: -0.01em; margin: 0 0 4px; }}
  .audience {{ color: var(--ink); opacity: .72; margin: 0 0 28px; max-width: 70ch; }}
  .page {{ background: var(--surface); border-radius: 16px; padding: 24px; margin-bottom: 20px; }}
  .page h2 {{ margin: 0 0 4px; font-size: 18px; font-weight: 600; }}
  .intent {{ margin: 0; opacity: .72; }}
  .serves {{ margin: 8px 0 0; font-size: 12.5px; opacity: .65; }}
  .vgrid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 16px; }}
  .visual {{ background: var(--raised); border-radius: 12px; padding: 16px; }}
  .visual h4 {{ margin: 0 0 10px; font-size: 14px; font-weight: 600; }}
  .vgrid .visual {{ min-width: 0; }}
  .kpi {{ grid-column: span 1; }}
  .kpi.focus {{ grid-column: span 2; }}
  .kpi-label {{ font-size: 13px; opacity: .72; }}
  .kpi-value {{ font-size: 30px; font-weight: 600; color: var(--accent); font-variant-numeric: tabular-nums; }}
  .delta {{ font-size: 13px; opacity: .72; margin-left: 8px; }}
  .brow {{ display: flex; align-items: center; gap: 8px; margin: 6px 0; }}
  .blabel {{ width: 90px; font-size: 13px; opacity: .8; flex: none; }}
  .btrack {{ flex: 1; height: 10px; background: var(--surface); border-radius: 999px; overflow: hidden; }}
  .bfill {{ display: block; height: 100%; background: var(--accent); border-radius: 999px; }}
  .bval {{ font-size: 12.5px; opacity: .8; font-variant-numeric: tabular-nums; }}
  svg {{ width: 100%; height: auto; display: block; }}
  .tick {{ font-size: 11px; fill: var(--ink); opacity: .65; text-anchor: middle; font-family: inherit; }}
  .donut {{ width: 160px; height: 160px; border-radius: 50%; margin: 4px auto; display: flex; align-items: center; justify-content: center; }}
  .hole {{ width: 96px; height: 96px; border-radius: 50%; background: var(--surface); display: flex; align-items: center; justify-content: center; font-weight: 600; }}
  .legend {{ display: flex; gap: 12px; flex-wrap: wrap; justify-content: center; margin-top: 10px; font-size: 12.5px; }}
  .lg {{ display: inline-flex; align-items: center; gap: 5px; }}
  .dot {{ width: 8px; height: 8px; border-radius: 50%; background: var(--accent); }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; }}
  th {{ text-align: left; font-weight: 400; font-size: 12px; opacity: .7; padding: 4px 10px 6px 0; }}
  td {{ padding: 6px 10px 6px 0; border-top: 1px solid color-mix(in srgb, var(--ink) 8%, transparent); }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .num {{ font-variant-numeric: tabular-nums; }}
  .openq {{ background: var(--raised); border-radius: 16px; padding: 20px 24px; }}
  .openq h2 {{ margin: 0 0 8px; font-size: 16px; }}
  .openq ul {{ margin: 0; padding-left: 20px; }}
  .openq li {{ margin: 4px 0; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>{title}</h1>
  <p class="audience">{esc(spec.get("audience", ""))} · {esc(spec.get("purpose", ""))}</p>
  {pages}
  {oq_html}
</div>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="Generate the HTML wireframe from a dashboard-spec + org theme.")
    ap.add_argument("--spec", required=True, help="dashboard-spec.json (validated)")
    ap.add_argument("--theme", required=True, help="org-theme.json (design tokens)")
    ap.add_argument("--out", required=True, help="output wireframe .html")
    args = ap.parse_args()
    spec = json.load(open(args.spec, encoding="utf-8"))
    theme = json.load(open(args.theme, encoding="utf-8"))
    html_out = render(spec, theme)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(html_out)
    print(f"wireframe -> {args.out} ({len(spec.get('pages', []))} pages, "
          f"{sum(len(p.get('visuals', [])) for p in spec.get('pages', []))} visuals, "
          f"{len(html_out)} bytes, deterministic)")


if __name__ == "__main__":
    main()
