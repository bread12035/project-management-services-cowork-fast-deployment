# What to do on the Claude Code side

You are in Claude Code (or any environment with a shell) and the user pasted a `bundle` or a packet.

1. If you just received `bundle` text: restore the files into the project folder using the `=== FILE: path ===` separators; `side` in `handoff/config.json` must be `code`. The scripts use only the Python standard library.
2. When the user pastes a packet, save it to a file and verify it:
   - `python pm/skills/pm-handoff/scripts/handoff.py verify packet.txt` (verify only)
   - `python pm/skills/pm-handoff/scripts/handoff.py show packet.txt` (human-readable text for the user)
   - After it passes, `apply packet.txt`: specs go to `specs/openspec/<id>/spec.md`, other items to `handoff/state/`, and the log is updated.
3. Implement from the spec; when done, produce the report with `make-report`:
   `python pm/skills/pm-handoff/scripts/handoff.py make-report --reply-to HO-0007 --status applied --progress T-106=100:review --notes "..."`
4. Give the whole output (with BEGIN/END) in a single code block and ask the user to paste it back into Cowork.
5. If you find a problem in the spec, **do not change the spec yourself**; put it in the report's `spec_change_requests` (or `feature_change_requests`) so Cowork decides.

## Error handling
When verification fails, tell the user the `code` and `detail` as they are; for `missing_parent` ask the user to paste the previous packet first. **Never** bypass verification and write files directly.
