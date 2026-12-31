---
name: pm-db
description: Create or upgrade the project-management database of a project (project.db, rebuilt from project.sql) and load starting data. Use to initialise, rebuild or migrate the database.
---

# pm-db: the database

`projects/<id>/project.sql` (loaded into `project.db`) is the single source of truth (SQLite, no WAL). Every other file (`specs/`, the view, the report) is derived from it.

> Rule: **every write goes through `ops.apply_batch`** (the scripts are single-op wrappers). Never run INSERT / UPDATE / DELETE against the database directly.

## When to use
- Start over: `--force` (backs up to `backups/` first).
- Version upgrade, only add missing tables / indexes / triggers: `--migrate` (existing data untouched).

## Rules
- An existing db is not overwritten without `--force`.
- Do not keep the `.db` in a synced folder (OneDrive, Dropbox): the sync client may copy the file mid-write.
- Before every batch, `common.backup_db()` makes a backup and keeps the latest `backup_keep` (default 10).
- `meta.rev` goes up by 1 only when a batch really changed something; `meta.schema_version` marks the schema version (now 3).

## Details
Columns, state machines and rules: `references/schema.md`; the SQL is in `assets/schema.sql`.
