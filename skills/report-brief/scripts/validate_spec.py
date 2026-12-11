#!/usr/bin/env python3
"""Validate a dashboard-spec (the frozen brief) before anything is built.

The brief is the contract every later step (wireframe, handover) executes
against — revising it is cheap, rebuilding visuals is not. Invalid specs exit 1
with an itemized list. Mechanical checks only; semantic quality is the model's.
"""
import argparse
import json
import sys

VISUAL_TYPES = {"kpi", "bar", "line", "donut", "table"}


def sample_ok(v):
    t = v.get("type")
    if t == "kpi":
        return isinstance(v.get("sample"), (int, float))
    if t in ("bar", "line", "donut"):
        s = v.get("sample")
        return isinstance(s, dict) and len(s) >= 2 and all(isinstance(x, (int, float)) for x in s.values())
    if t == "table":
        return bool(v.get("columns")) and bool(v.get("sample_rows"))
    return False


def validate(spec):
    errors = []
    if not spec.get("title"):
        errors.append("title: missing")
    if not spec.get("audience"):
        errors.append("audience: missing — who reads this and what do they already know")
    if not spec.get("purpose"):
        errors.append("purpose: missing — the one outcome this report exists to drive")

    dq = spec.get("decision_questions", [])
    if not isinstance(dq, list) or not (2 <= len(dq) <= 5):
        errors.append(f"decision_questions: must be 2 to 5 (design-brief rule), got {len(dq)}")

    pages = spec.get("pages", [])
    if not isinstance(pages, list) or not pages:
        errors.append("pages: must be a non-empty list")
        pages = []

    names = set()
    for i, p in enumerate(pages):
        name = p.get("name")
        if not name:
            errors.append(f"pages[{i}]: missing name")
        if name in names:
            errors.append(f"pages[{i}]: duplicate page name {name!r} — one job per page")
        names.add(name)
        if not p.get("intent"):
            errors.append(f"pages[{i}] ({name}): missing intent — one job per page")
        serves = p.get("serves")
        if not isinstance(serves, list) or not serves:
            errors.append(f"pages[{i}] ({name}): serves must list decision-question indices it answers")
        else:
            for s in serves:
                if not isinstance(s, int) or not (0 <= s < len(dq)):
                    errors.append(f"pages[{i}] ({name}): serves index {s!r} out of range "
                                  f"(decision_questions has {len(dq)})")
        visuals = p.get("visuals", [])
        if not isinstance(visuals, list) or not visuals:
            errors.append(f"pages[{i}] ({name}): at least one visual required")
        for j, v in enumerate(visuals or []):
            label = v.get("title") or v.get("label") or f"visual {j}"
            if v.get("type") not in VISUAL_TYPES:
                errors.append(f"pages[{i}] ({name}) visual {j} ({label}): type must be one of {sorted(VISUAL_TYPES)}")
            if not v.get("measure"):
                errors.append(f"pages[{i}] ({name}) visual {j} ({label}): missing measure")
            if not sample_ok(v):
                errors.append(f"pages[{i}] ({name}) visual {j} ({label}): sample data missing or wrong shape "
                              "(kpi: number; bar/line/donut: dict of >=2 numbers; table: columns + rows) — "
                              "the wireframe never invents numbers")

    # coverage: every decision question served by at least one page
    served = set()
    for p in pages:
        for s in p.get("serves", []) or []:
            if isinstance(s, int) and 0 <= s < len(dq):
                served.add(s)
    for idx, q in enumerate(dq):
        if idx not in served:
            errors.append(f"decision_questions[{idx}] ({q!r}): not served by any page")

    oq = spec.get("open_questions", [])
    if oq is not None and not isinstance(oq, list):
        errors.append("open_questions: must be a list (guesses are flagged, never silently filled)")
    return errors


def main():
    ap = argparse.ArgumentParser(description="Validate a dashboard-spec before building.")
    ap.add_argument("--spec", required=True, help="dashboard-spec.json")
    args = ap.parse_args()
    try:
        spec = json.load(open(args.spec, encoding="utf-8"))
    except Exception as e:
        print(f"ERROR: unreadable spec: {type(e).__name__}: {e}")
        sys.exit(1)
    errors = validate(spec)
    if errors:
        print("ERROR: invalid brief — nothing built. Fix the following:")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)
    print(f"brief ok: {len(spec['pages'])} pages, {len(spec['decision_questions'])} decision questions, "
          f"{sum(len(p.get('visuals', [])) for p in spec['pages'])} visuals")


if __name__ == "__main__":
    main()
