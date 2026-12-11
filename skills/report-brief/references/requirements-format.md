# Requirements document format: the standards this skill applies

## ISO/IEC/IEEE 29148 discipline (the requirements engineering standard)

Every requirement gets: a **unique ID** (R-01, R-02…), is **unambiguous and
verifiable** (a tester could check it), and is **traceable** to its source (the
meeting date + speaker or decision ID). Requirements that fail "verifiable" are
rewritten until they pass — "the dashboard should be nice" is not a requirement.

## User stories: INVEST + Given/When/Then

Stories follow `As a <user>, I want <goal>, so that <value>` with 2–4 testable
acceptance criteria in Given/When/Then. Stories must be Independent, Negotiable,
Valuable, Estimable, Small, Testable — vertically sliced (a whole slice of
value, not a technical layer). Keep each story to 1–3 days of work.

## Kimball anchoring (the BI-specific standard)

BI requirements are anchored to **business processes and the questions the
report must answer**, not feature lists. For each decision question record:
- the **business question** in the stakeholder's words,
- the **measures** (with definitions and sources — which model/table),
- the **dimensions** the answer must slice by (region, category, month),
- the **grain** of the answer (monthly? daily? per transaction?).

A requirements doc that cannot name the measures and dimensions behind a
decision question is not done.

## Document structure (assets/requirements-template.md)

Meeting header (date, attendees, source) → Topic minutes → Decisions
(ID, decision, owner, rationale) → Actions (ID, action, owner, due) →
Stakeholder information requests → Requirements (R-01…, each traceable to a
decision or moment in the transcript) → Data needs (measures, dimensions,
sources, grain) → Assumptions → Open questions.

## Assumptions policy

Never block on questions you can default: write the default into the document,
mark it as an assumption, and list it under Open questions. Blocking questions
are for true gaps: contradictions between requirements, measures with no source,
or two stakeholders who were told different things.
