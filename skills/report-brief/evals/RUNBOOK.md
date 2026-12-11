# How to run the report-brief evals

## Tier 1 — script checks (local, no LLM, ~5s)

```bash
bash evals/run_all.sh
```

16 checks across three files:
- `test_clean.py` — VTT speakers/turns, Recap DOCX shape, pasted text, unattributed honesty, empty input exits 1
- `test_validate.py` — golden brief passes; violation spec exits 1 itemized (2–5 questions rule, out-of-range serves, missing measure, unserved question); sample-data rejection; unreadable spec
- `test_generate.py` — byte-identical determinism, design pass on golden, stray hex rejected, unserved question rejected, accent discipline enforced, bad-theme contrast rejected

## Tier 2 — agent-level evals (needs an agent)

`evals/evals.json` — one eval per mode (D, R, P, I, E). Run with the skill
attached plus baseline runs without it, into a sibling workspace
(`report-brief-workspace/iteration-N/`). Grade assertions, review outputs by
eye, iterate. Eval artifacts stay out of the skill folder.

## M365 upload

Zip `skills/report-brief` with SKILL.md at the zip root. Exclude evals/ and
assets/fixtures/ for the leanest production package; the depth is flat (max 3
components). All script packages are preinstalled in M365 (python-docx).
