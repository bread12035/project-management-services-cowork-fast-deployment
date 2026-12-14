---
name: pm-db
description: Create or upgrade the project-management database software_factory.db (sample data in project_A.db) and load starting data. Use to initialise, rebuild or migrate the database.
---

# pm-db: the database

`software_factory.db` (`db` in `pm/config.json`) is the single source of truth (SQLite, no WAL). Every other file (`specs/`, the view, the report) is derived from it.

> Rule: **every write goes through `ops.apply_batch`** (the scripts are single-op wrappers). Never run INSERT / UPDATE / DELETE against the database directly.

## When to use
- First creation of a Software Factory: `python pm/skills/pm-db/scripts/init_db.py --factory` (project name and the first requirement R-1; all 8 steps "not done"; rev 0).
- Sample data: `--sample` (only for a freshly created, rev = 0 database; use either `--sample` or `--factory`).
- Start over: `--force` (backs up to `backups/` first).
- Version upgrade, only add missing tables / indexes / triggers: `--migrate` (existing data untouched).

## Rules
- An existing db is not overwritten without `--force`.
- Only `init_db.py` (`--factory` calls `ops_factory.req_add` directly and does not move rev), `pm/lib/sample.py` and tests may write without ops. Everything else goes through ops.
- Do not keep the `.db` in a synced folder (OneDrive, Dropbox): the sync client may copy the file mid-write.
- Before every batch, `common.backup_db()` makes a backup and keeps the latest `backup_keep` (default 10).
- `meta.rev` goes up by 1 only when a batch really changed something; `meta.schema_version` marks the schema version (now 3).
- Several `.db` files may exist in one repo (`software_factory.db`, `project_A.db`). The project instruction asks the agent to list them and ask which one to use before working.

## Details
Columns, state machines and rules: `references/schema.md`; the SQL is in `assets/schema.sql`.
