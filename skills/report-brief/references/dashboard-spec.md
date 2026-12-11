# The dashboard brief: schema and field guidance

The brief is one approved spec frozen before any wireframe or handover. Adapted
from the design-brief pattern in the Power BI agentic reference
(create-pbi-report): "revising the brief is cheap; rebuilding bound visuals is
not." If a field is still a guess, mark it and flag it to the user.

```json
{
  "title": "what the report is called",
  "audience": "who reads this and what they already know",
  "purpose": "the one outcome this report exists to drive",
  "decision_questions": ["2 to 5 questions a viewer answers at a glance"],
  "pages": [
    { "name": "Overview",
      "intent": "the page's one job",
      "serves": [0],
      "visuals": [
        {"type": "kpi",   "label": "Total Sales", "measure": "Total Sales",
         "sample": 1240000, "delta": "+5% vs target"},
        {"type": "bar",   "title": "Sales by region", "measure": "Total Sales",
         "dimension": "Region", "sample": {"North": 340000, "South": 310000}},
        {"type": "line",  "title": "Monthly sales vs target", "measure": "Total Sales",
         "dimension": "Month", "sample": {"Apr": 92000, "May": 101000}},
        {"type": "donut", "title": "Mix by category", "measure": "Total Sales",
         "dimension": "Category", "sample": {"Hardware": 520000, "Software": 410000}},
        {"type": "table", "title": "Detail", "columns": ["Region", "Sales"],
         "sample_rows": [["North", 340000]]}
      ] }
  ],
  "design_identity": { "theme": "org-theme", "signature": "the few repeated choices" },
  "delivery_target": { "surface": "Teams / M365 Copilot", "page_size": "1280x720", "mobile": "not required" },
  "open_questions": ["defaults and unresolved gaps, never silently filled"]
}
```

## Field rules

- **decision_questions: 2 to 5.** These are what a viewer answers at a glance;
  every page must serve at least one, every question must be served by a page.
- **pages: one job per page.** A page with two intents becomes two pages.
- **visual types**: kpi, bar, line, donut, table. KPIs carry `label`, `measure`,
  `sample` (number), optional `delta`. bar/line/donut carry `dimension` +
  `sample` (dict of ≥2 numbers). tables carry `columns` + `sample_rows`.
- **sample data is illustrative** and comes from the user or is marked as a
  placeholder — the wireframe labels it; nobody mistakes it for real values.
- **design_identity.signature** records the few repeated, recognizable choices
  (single accent on the focus measure; KPI as value + small variance).
