# Interpretation: confidence tiers and the assumptions policy

| Tier | Meaning | Behavior |
|---|---|---|
| `decision` | Explicitly agreed in the meeting (or written in a supplied doc) | Record with owner + rationale; traceable ID. |
| `inferred` | Strongly implied but not stated verbatim | Record, mark as inferred, show to the user in the summary. |
| `unclear` | Missing, contradicted, or unattributed | Goes to Open questions. Never guessed, never assigned a guesser. |

## Assumptions policy (mode R and I especially)

Defaults are written into the document as assumptions and listed under Open
questions — the user corrects them, rather than being interrogated before
anything exists. Blocking questions are reserved for: contradictions between
requirements, a measure with no source, or two stakeholders given different
answers.

## Sample-data policy

The wireframe renders the brief's `sample` values and labels them as
illustrative. Real values appear only when the report is built against the
model. A wireframe number is never a fact.
