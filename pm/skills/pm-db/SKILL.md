---
name: pm-db
description: Create or upgrade the project-management database project_A.db and load sample data. Use to initialise, rebuild or migrate the database.
---

# pm-db: the database

`project_A.db` is the single source of truth (SQLite, no WAL). Every other file (`specs/`, the view, the report, request spec.md files) is derived from it.

> Rule: **every write goes through `ops.apply_batch`** (the scripts are single-op wrappers). Never run INSERT / UPDATE / DELETE against `project_A.db` directly.

## When to use
- First creation: `python pm/skills/pm-db/scripts/init_db.py --sample` (`--sample` loads sample data; only for a freshly created, rev = 0 database).
- Start over: `--force` (backs up to `backups/` first).
- Version upgrade, only add missing tables / indexes / triggers: `--migrate` (existing data untouched).

## Rules
- An existing db is not overwritten without `--force`.
- Only `init_db.py`, `pm/lib/sample.py` and tests may write without ops. Everything else goes through `crud.py apply-batch`.
- Do not keep the `.db` in a synced folder (OneDrive, Dropbox): the sync client may copy the file mid-write.
- Before every batch, `common.backup_db()` makes a backup and keeps the latest `backup_keep` (default 10).
- `meta.rev` goes up by 1 only when a batch really changed something; `meta.schema_version` marks the schema version (now 3).
- Several `.db` files may exist in one repo. The project instruction asks the agent to list the available `.db` files and ask which one to use before working (the repo currently has `project_A.db`).

## Details
Columns, state machines and rules: `references/schema.md`; the SQL is in `assets/schema.sql`.
