---
name: pm-handoff
description: Hand a task or feature to Claude Code or a colleague as a handoff/3 packet, or verify and apply a received packet or report. Use for "hand off", "commit", "push to code", or when a packet is pasted.
---

# pm-handoff: handoff

> The Handoff page no longer uses this packet path: it packs the codebase with the `pack-deploy-to-onprem` skill (see `pm-factory/references/code-pages.md`). This skill and `handoff.py` remain for the older git-style packets.

Specs, the Feature Map slice, review findings and decisions travel between Cowork, Claude Code and colleagues as **handoff/3 packets** (like a git commit: stream, parent, `body_hash`). A packet is **text**: paste the whole block, no shared file system needed.

## Send (Cowork -> Code / colleague)
1. Pick what to hand over (the Handoff page, or the user says it): `crud.py export-items --to code --task T-105 --kinds spec,features,tasks --out /tmp/items.json` (or `--feature F1-3`). Available kinds: `spec`, `features`, `tasks`, `decisions`, `acceptance`, `review`, `notes`, `arch`, `infra_ref`.
2. `python pm/skills/pm-handoff/scripts/handoff.py commit --items /tmp/items.json --to code --message "..."`.
3. Give the whole output (including `-----BEGIN HANDOFF-----` / `-----END HANDOFF-----`) in **one code block**; write the task's `handoff_to` / `handoff_state=pending` back to the database with `task.set`.
4. If the previous packet is not confirmed yet (`ahead` > 0) the commit is refused by default; add `--stack` only when the user really wants to send several in a row.

## Receive (report)
`handoff.py apply` writes and logs only after verification passes; the report updates `acked` and prints **suggested pm-changes** (progress, status) plus spec and feature change requests. **Suggestions are never applied automatically**: show them to the user, then go through pm-crud. If verification fails (`bad_body_hash`, `missing_parent`, `base_mismatch`, ...) tell the user as it is; do not force it.

## Commands
`status`, `commit`, `show`, `verify`, `apply`, `make-report`, `head`, `log`, `bundle` (prints a text bundle to paste into Claude Code).

## Rules
- `pm-handoff/scripts/` **must stay self-contained**: `hash.py` and `handoff.py` must not import `pm/lib` or read the .db, because they are pasted as they are into the Claude Code environment.
- Scope defaults to `internal`; for outside use pass `--scope external-safe` after checking that nothing internal is inside.
- Packet format and error codes: `references/packet-spec.md`; the Claude Code side: `references/code-side-guide.md`.
