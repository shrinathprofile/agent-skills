---
name: report-brief
description: Power BI report requirements gathering for new and existing reports — meeting analysis, automated documentation, wireframes, and development handover. Use when the user brings a meeting transcript, rough notes, an idea, an existing report with change requests, or an existing requirements document and wants topic-based minutes, decisions and actions, a requirements document, a dashboard wireframe (HTML preview), a frozen dashboard brief, or a developer handover package. Triggers include "document this meeting", "requirements from this transcript", "make a wireframe", "preview dashboard", "build brief", "handover package", "scope a report", "what should this dashboard show". This skill routes by what you arrive with and what you need — documentation only, requirements only, preview only, or the full pipeline.
---

# Report brief: requirements gathering for Power BI reports

One contract — the **frozen brief** — drives everything. Revising it is cheap;
rebuilding visuals is not. Routes by what the user arrives with; every mode ends
at a real artifact.

## Intake table — route first, then run only that mode's stages

| They arrive with | They ask for | Mode | Stages |
|---|---|---|---|
| transcript / notes | "document this meeting" | **D · Documentation** | clean → analyze → minutes + requirements doc |
| transcript / notes | "the requirements doc" | **R · Requirements** | clean → analyze → requirements doc (assumptions inline, not blocking) |
| requirements doc | "make the preview / wireframe" | **P · Preview** | validate doc → brief → wireframe → design check |
| an idea only | "I need a dashboard for…" | **I · Idea** | 3–4 gap questions → brief → preview |
| existing report + change ask | "assess / redesign this" | **E · Existing** | current state + ask → revised brief → wireframe → handover |
| anything | "developer handover package" | handover add-on | brief → wireframe → build checklist |

Rules that hold in every mode:
- **Never invent numbers.** Sample values in the brief come from the user or are
  explicitly marked as placeholders to be replaced at build time.
- **Assumptions, not interrogations.** Defaults are written into the document and
  flagged in `open_questions`; blocking questions are reserved for true gaps
  (contradictions, measures with no source).
- **Every decision carries its owner and rationale; every action its owner and
  due date.** Unattributed statements are marked unattributed, never assigned.

## Stage 1 — Meeting analysis (modes D, R)

1. Get the transcript: Teams Recap DOCX, .vtt, or pasted text — see
   `references/transcript-formats.md` for the export steps and format quirks.
2. `python scripts/clean_transcript.py --input <file> --out turns.json`
   (or `--text "…"`). Read `turns.json` section by section for long meetings —
   never the raw dump in one gulp.
3. Extract: topic-based minutes, decisions (owner + rationale), actions (owner +
   due), stakeholder information requests, candidate reporting requirements.
4. Write the requirements doc following `assets/requirements-template.md` and
   `references/requirements-format.md` (ISO-29148 discipline: IDs, verifiable,
   traceable to the meeting; INVEST stories; Kimball anchoring — business
   questions first, then measures, dimensions, grain).

## Stage 2 — The brief (modes R, P, I, E)

Build `dashboard-spec.json` per `references/dashboard-spec.md`: `title`,
`audience`, `purpose`, 2–5 `decision_questions`, `pages` (one job per page, each
`serves` named questions), `visuals` (type, measure, dimension, sample data),
`design_identity`, `delivery_target`, `open_questions`.

Then the gate:
`python scripts/validate_spec.py --spec dashboard-spec.json` — exit 1 is
itemized; fix and re-validate. The brief is frozen once the user approves it.

## Stage 3 — Design & wireframe (modes P, I, E; add-on for D/R)

1. `python scripts/generate_preview.py --spec dashboard-spec.json --theme assets/org-theme.json --out wireframe.html`
   — deterministic: same brief + same theme = byte-identical wireframe.
2. `python scripts/validate_design.py --html wireframe.html --spec dashboard-spec.json --theme assets/org-theme.json`
   — enforces the org guide mechanically (token-only colors, contrast, accent
   discipline, question coverage).
3. Read `references/design-rules.md` (the org's guide) for anything the
   validator cannot check, and say what you checked mechanically vs by judgment.

## Stage 4 — Development handover (add-on, any mode)

Assemble the package when the user wants it:
- the requirements doc (the documentation),
- `dashboard-spec.json` (the frozen brief),
- `wireframe.html` (the design),
- `build-checklist.md` from `assets/build-checklist-template.md` — tables,
  measures with definitions, visuals per page, filters/RLS, source and refresh
  notes. This is what the developer builds against without attending the call.

## Footguns

- **Teams transcripts**: users download the Recap DOCX or grab the .vtt from the
  recording's OneDrive/SharePoint — the export steps are in
  `references/transcript-formats.md`; share them when someone is stuck.
- **Unattributed statements** stay unattributed. Decisions without owners go to
  open questions.
- **The org theme is the only styling source.** If `assets/org-theme.json` is
  still the placeholder, say so — design checks against a placeholder are not
  org design checks.
- **Sample data in the wireframe is illustrative.** Label it in the summary so
  nobody mistakes wireframe numbers for real ones.
- Long transcripts: process per section; open questions accumulate across
  sections into one list.

## Verify before finishing

1. The brief validates (exit 0) and the user has seen the decision questions.
2. The wireframe passes the design check, or violations are listed for the user.
3. Every artifact the user asked for exists and is named for its meeting
   (`briefs/YYYY-MM-DD-<topic>.md` convention when they save manually).
4. Open questions are listed, not lost.

## Reference map

```yaml
references/transcript-formats.md:   Teams export steps (Recap DOCX, .vtt, paste) + format quirks
references/requirements-format.md:  doc standards: ISO-29148 discipline, INVEST + G/W/T, Kimball anchoring
references/dashboard-spec.md:       the brief schema with field-by-field guidance
references/design-rules.md:         SLOT — the org design guide (prose rules) the user fills
references/interpretation.md:       decision / inferred / unclear tiers; assumptions policy
scripts/clean_transcript.py:        transcript -> turns JSON (DOCX, VTT, pasted)
scripts/validate_spec.py:           the brief gate
scripts/generate_preview.py:        brief + theme -> deterministic wireframe.html
scripts/validate_design.py:         mechanical design-rule enforcement
assets/org-theme.json:              SLOT — org theme JSON (design tokens)
assets/design-guide/:               SLOT — org design files (md/docx/pptx) as provided
assets/fixtures/:                   sample transcript, golden spec, violation spec, placeholder theme
evals/:                             script checks (no LLM) + mode evals + RUNBOOK
```
