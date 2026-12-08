---
name: pm-request
description: Run Request & Design: save a pasted URD or conversation as a backup, clarify it with Grill-me, write spec.md with traceability, run the doc review, and turn accepted proposals into features. Use when the user pastes a URD or a conversation, or says "grill me", "write the spec", "review the spec".
---

# pm-request: Request & Design

A **request** takes the user from raw input to a clarified, reviewed spec. It is the first page of the view. The talking happens in the Cowork chat; the page shows the result and keeps the backups. Status: `intake -> clarifying -> spec -> review -> done`.

## Flow (all in the Cowork chat)
1. **Start**: `request.py start --title T [--feature F1-3]` (or the user added a `request.start` op in the view).
2. **Intake**: the user pastes a URD (user requirement document) **or** a conversation (the page offers a copy-prompt card for each). Save it unchanged: `request.py add-source REQ-n --kind urd|conversation --title T` (text on stdin or `--file`). It is backed up as `specs/requests/REQ-n/backup/urd-1.md` / `conversation-1.md`.
3. **Clarify with Grill-me** (default skill `/grill-me`, changeable per request): read the sources, ask **one question at a time** (`request.py ask`), wait for the answer (`answer`), and record what it settled (`item --kind decision|goal|open`). The Q&A is backed up as `backup/grill.md`. Every `request_refresh_every` (default 3) answers, rebuild the view and republish the artifact.
4. **Write the spec**: `request.py write-spec REQ-n` with the body (Requirements, Design, Acceptance criteria). Cite sources inline like `[URD-1 R2, Q2]`. The script appends a **Traceability** block (sources with hash and backup path, the Q&A, decisions, open questions) and writes `specs/requests/REQ-n/spec.md`. If someone edited spec.md by hand, the new text goes to `spec.md.new` instead (hash guard).
5. **Design** (optional): `request.design` is an R op; load the selected design skill (default `/plan-system-design`) and add advice / refine the Design section. Architecture drawing is handled by pm-arch.
6. **Review**: see below.
7. **Propose features**: `request.py propose REQ-n --temp-id F1-3-1 --title T [--parent F1-3] [--needs F1-1]`. The user accepts or rejects in the view (`proposal`).
8. **Finish**: `request.py finish REQ-n` writes the accepted proposals into the Feature Map (status `draft`), marks the request `done`, and asks whether to expand the spec into tasks (`spec.expand`).

## Doc review with `/elephant-goldfish-doc-reviewer`
- The user presses **Review** in the view (`request.review`, needs a spec). That records a pending review and leaves an `agent_todo`.
- Run `/elephant-goldfish-doc-reviewer` on `specs/requests/REQ-n/spec.md` (a fresh, read-only reviewer context), then write the result: `request.py review-add REQ-n --file review.json` with `{"verdict": "approve|revise|blocked", "summary": "...", "report": "detailed notes", "findings": [{"severity": "blocker|major|minor|nit", "section": "...", "finding": "...", "suggestion": "..."}]}`.
- The script writes the review report to `specs/requests/REQ-n/reviews/review-<n>.md` and the findings appear in the view.
- The user accepts or rejects each finding (`finding.set`). For each **accepted** finding, update the spec (`write-spec`) and mark it `fixed` (`request.py finding ID --status fixed`). A review of an older spec version is shown as "spec changed since".

## Commands
```
python pm/skills/pm-request/scripts/request.py list | show REQ-1 [--json]
python pm/skills/pm-request/scripts/request.py start --title T [--feature F1-3]
python pm/skills/pm-request/scripts/request.py add-source REQ-1 --kind urd|conversation --title T [--file F]
python pm/skills/pm-request/scripts/request.py ask REQ-1 --question Q [--option O ...] | answer REQ-1 SEQ --text A | skip REQ-1 SEQ
python pm/skills/pm-request/scripts/request.py item REQ-1 --kind goal|decision|open --text T [--from-seq N]
python pm/skills/pm-request/scripts/request.py skill REQ-1 --role clarify|design|review --skill NAME
python pm/skills/pm-request/scripts/request.py write-spec REQ-1 [--file F] | design REQ-1 | review REQ-1 | review-add REQ-1 --file R.json
python pm/skills/pm-request/scripts/request.py finding ID --status accepted|rejected|fixed
python pm/skills/pm-request/scripts/request.py propose REQ-1 --temp-id ID --title T | proposal REQ-1 ID accept|reject | finish REQ-1
```

## Rules
- Keep source text **unchanged**; never summarise it into the backup.
- One Grill-me question at a time; record decisions as you go so the spec can cite them.
- Never write the spec before the user confirmed the key answers, and never mark findings accepted or fixed on your own.
- After each of these steps rebuild the view (`build_view.py`) and republish the artifact so the page shows the result.

Protocols: `references/grill-protocol.md`, `references/spec-format.md`.
