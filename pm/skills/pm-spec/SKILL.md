---
name: pm-spec
description: Manage spec files (OpenSpec and request specs), sync versions and hashes, and expand refactor sub-tasks. Use for "expand refactor", "sync specs".
---

# pm-spec: specs

Spec files live in `specs/`: OpenSpec specs in `specs/openspec/<id>/spec.md`, and the spec of each request in `specs/requests/REQ-n/spec.md` (written by pm-request). The database records the version and hash of every spec.

## Flow
- **Sync**: "sync specs" -> `python pm/skills/pm-spec/scripts/spec.py sync` (or the batch op `spec.sync`). If the content changed: version +1 and the hash is updated; if tasks are tied to the spec, remind the user of their status.
- **Expand refactor sub-tasks**: "expand refactor-xxx" -> put a `spec.expand` op -> you read the spec and produce a draft of sub-tasks (`expand-draft.json`: steps[title, stage, workdays]) for the user to read; only **after approval** write them with `task.add` (`parent_id`, `spec_id`).
- **Adopt design advice**: `advice.adopt` (marks the advice as adopted; whether to change a spec or tasks because of it is a separate `task.set` or a request).

## Rules
- Request specs are **derived** from the database (body + traceability); edit them through pm-request, not by hand (a hand edit is detected by the hash guard and written to `spec.md.new`).
- Always compute hashes with `pm-handoff/scripts/hash.py` (NFC, LF, trailing whitespace stripped, first 8 digits of SHA-256); do not write a second algorithm.
- Specs above 50 KB should be split (a handoff warns about it).

Details: `references/expand-protocol.md`.
