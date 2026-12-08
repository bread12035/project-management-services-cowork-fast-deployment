# Spec format (`specs/requests/REQ-n/spec.md`)

The agent writes only the **body**; the script adds the title line and the Traceability block.

```
## Requirements
- <one testable sentence> [URD-1 R2, Q2]

## Design
- <how, in a few lines> [Q3]

## Acceptance criteria
- Given ... when ... then ...
```

- Every requirement cites a source label (`URD-1`, `CONV-1`) and/or a question (`Q3`).
- Open questions are not hidden in the body: record them with `item --kind open`; they appear in Traceability.
- Traceability block (generated): sources with hash and backup file, the Clarification Q&A, decisions, open questions, and a pointer to `backup/grill.md`.
- Files per request: `spec.md`, `backup/urd-<n>.md`, `backup/conversation-<n>.md`, `backup/grill.md`, `reviews/review-<n>.md`.
- `spec.md` is derived from the database. If it was edited by hand the script writes `spec.md.new` and reports it; merge by asking the user.
