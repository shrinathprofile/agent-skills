# Confidence tiers and what to do with them

| Tier | Meaning | Your behavior |
|---|---|---|
| `matched` | The script found the value verbatim (label match, table cell) | Fill it. Report it. |
| `probable` | Value parsed after normalization (number/date parsing succeeded) | Fill it, and say so in the summary ("dates parsed as ISO"). |
| `degraded` | The source had no text layer; content came from OCR or is missing | Tell the user before they rely on it. OCR'd numbers still pass through reconciliation — a mismatch refuses to finish silently. |
| `unclear` | Field requested but not found, or ambiguity the script refused to guess | Goes to the **open questions** list. Never invented, never defaulted. |

## Open questions, not silent gaps

Every run ends with a report: reconciled figures, rows written, and the open
questions list. An item lands there when:

- a spec source existed in the extraction but had no value,
- a scanned page's OCR was unreadable for a field the user asked for,
- the user's guidance conflicts with the document's structure (e.g., a mapping
  source that cannot exist in this PDF — say which spec line and why),
- reconciliation failed and the user chose `--allow-mismatch`.

## Reconciliation is the trust boundary

The mapped sum vs the document's own claimed total is the one check that stops
the pipeline. `ok` means the math closes. `ALLOWED_MISMATCH` means the user
overrode it explicitly — always surface that line in your summary, never bury it.
