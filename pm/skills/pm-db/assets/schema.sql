-- project_A.db schema (Requirements v3.0); schema_version = 3
PRAGMA foreign_keys = ON;

-- ===== 1. Core tables =====
CREATE TABLE meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);  -- rev (integer, +1 per real change), project_name, schema_version (=3), sample

CREATE TABLE specs (
  id         TEXT PRIMARY KEY,
  kind       TEXT NOT NULL CHECK (kind IN ('plan','openspec','request','design','other')),
  path       TEXT NOT NULL,
  status     TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','active','done','superseded')),
  version    INTEGER NOT NULL DEFAULT 1,
  hash       TEXT,
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);  -- status: active = "approved" in the UI

CREATE TABLE tasks (
  id            TEXT PRIMARY KEY CHECK (id GLOB 'T-[0-9]*'),
  title         TEXT NOT NULL,
  stage         TEXT NOT NULL CHECK (stage IN ('Requirements','Design','Build','Refactor','Test','Verify')),
  status        TEXT NOT NULL DEFAULT 'backlog' CHECK (status IN ('backlog','todo','doing','review','done')),
  owner         TEXT,
  skill         TEXT,
  spec_id       TEXT REFERENCES specs(id),
  start_date    TEXT CHECK (start_date IS NULL OR start_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
  end_date      TEXT CHECK (end_date   IS NULL OR end_date   GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
  pct           INTEGER NOT NULL DEFAULT 0 CHECK (pct BETWEEN 0 AND 100),
  parent_id     TEXT REFERENCES tasks(id),
  approval      TEXT NOT NULL DEFAULT 'none' CHECK (approval IN ('none','pending','approved')),
  approval_at   TEXT,
  handoff_to    TEXT,
  handoff_state TEXT NOT NULL DEFAULT 'none' CHECK (handoff_state IN ('none','pending','accepted')),
  note          TEXT,
  created_at    TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  updated_at    TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  CHECK (start_date IS NULL OR end_date IS NULL OR end_date >= start_date)
);

CREATE TABLE task_deps (
  task_id    TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  depends_on TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  PRIMARY KEY (task_id, depends_on),
  CHECK (task_id <> depends_on)
);

CREATE TABLE events (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  entity   TEXT,                       -- T-106, F1-3, REQ-1, review:3 ...
  at       TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  who      TEXT NOT NULL,
  kind     TEXT NOT NULL,              -- same as the op name, e.g. task.set
  note     TEXT,
  batch_id TEXT
);

CREATE TABLE applied_batches (
  batch_id   TEXT PRIMARY KEY,
  base_rev   INTEGER,
  rev_after  INTEGER NOT NULL,
  applied_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  summary    TEXT
);

CREATE TRIGGER trg_tasks_updated AFTER UPDATE ON tasks
WHEN NEW.updated_at = OLD.updated_at
BEGIN
  UPDATE tasks SET updated_at = datetime('now','localtime') WHERE id = NEW.id;
END;

-- ===== 2. Feature Map (feature-first; hierarchy + dependencies) =====
CREATE TABLE requests (                                       -- one Request & Design workspace
  id         TEXT PRIMARY KEY CHECK (id GLOB 'REQ-[0-9]*'),
  title      TEXT NOT NULL,
  feature_id TEXT,                                            -- the feature this request is about (soft link)
  status     TEXT NOT NULL DEFAULT 'intake'
             CHECK (status IN ('intake','clarifying','spec','review','done','abandoned')),
  spec_body  TEXT,                                            -- spec text written by the agent (before the traceability block)
  spec_path  TEXT,                                            -- specs/requests/<id>/spec.md
  spec_hash  TEXT,                                            -- hash of the last generated spec.md (manual edit guard)
  runner     TEXT NOT NULL DEFAULT 'cowork' CHECK (runner IN ('cowork','code')),
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE features (
  id         TEXT PRIMARY KEY CHECK (id GLOB 'F[0-9]*'),    -- F1, F1-3, F1-2-1
  parent_id  TEXT REFERENCES features(id),                  -- hierarchy: epic -> feature -> sub-feature
  title      TEXT NOT NULL,
  summary    TEXT,
  status     TEXT NOT NULL DEFAULT 'todo' CHECK (status IN ('todo','draft','doing','review','done')),
  spec_id    TEXT REFERENCES specs(id),
  request_id TEXT REFERENCES requests(id) ON DELETE SET NULL,
  created_by TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  CHECK (parent_id IS NULL OR parent_id <> id)
);

CREATE TABLE feature_deps (                                   -- "feature depends on feature" (build order)
  feature_id TEXT NOT NULL REFERENCES features(id) ON DELETE CASCADE,
  depends_on TEXT NOT NULL REFERENCES features(id) ON DELETE CASCADE,
  PRIMARY KEY (feature_id, depends_on),
  CHECK (feature_id <> depends_on)
);

CREATE TABLE feature_tasks (
  feature_id TEXT NOT NULL REFERENCES features(id) ON DELETE CASCADE,
  task_id    TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  PRIMARY KEY (feature_id, task_id)
);

CREATE TABLE design_advice (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  task_id      TEXT REFERENCES tasks(id) ON DELETE SET NULL,
  spec_id      TEXT REFERENCES specs(id) ON DELETE SET NULL,
  request_id   TEXT REFERENCES requests(id) ON DELETE SET NULL,
  body         TEXT NOT NULL,
  source_skill TEXT NOT NULL,
  approved     INTEGER NOT NULL DEFAULT 0 CHECK (approved IN (0,1)),
  created_at   TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

-- ===== 3. Request & Design (intake -> clarify -> spec -> review) =====
CREATE TABLE request_sources (                                -- URD pasted in, or a conversation pasted in
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  request_id TEXT NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
  kind       TEXT NOT NULL CHECK (kind IN ('urd','conversation')),
  title      TEXT NOT NULL,
  body       TEXT NOT NULL,
  path       TEXT,                                            -- backup file under specs/requests/<id>/backup/
  hash       TEXT NOT NULL,
  added_at   TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  UNIQUE (request_id, hash)
);

CREATE TABLE request_questions (                              -- Grill-me Q&A (also backed up as grill.md)
  request_id  TEXT NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
  seq         INTEGER NOT NULL,
  skill       TEXT NOT NULL DEFAULT 'grill-me',
  question    TEXT NOT NULL,
  options     TEXT,                                           -- JSON array
  answer      TEXT,
  status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','answered','skipped')),
  asked_at    TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  answered_at TEXT,
  PRIMARY KEY (request_id, seq)
);

CREATE TABLE request_items (                                  -- distilled: goals / decisions / open questions
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  request_id TEXT NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
  kind       TEXT NOT NULL CHECK (kind IN ('goal','decision','open')),
  text       TEXT NOT NULL,
  from_seq   INTEGER,
  status     TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','resolved','dropped')),
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE request_proposals (                              -- features the request proposes to add to the Feature Map
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  request_id TEXT NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
  temp_id    TEXT NOT NULL,                                   -- e.g. F1-3
  title      TEXT NOT NULL,
  summary    TEXT,
  parent_id  TEXT,                                            -- existing or proposed feature id
  depends_on TEXT NOT NULL DEFAULT '[]',                      -- JSON array of feature ids
  status     TEXT NOT NULL DEFAULT 'proposed' CHECK (status IN ('proposed','accepted','rejected')),
  UNIQUE (request_id, temp_id)
);

CREATE TABLE request_skills (                                 -- which skill is used for which role in this request
  request_id TEXT NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
  role       TEXT NOT NULL CHECK (role IN ('clarify','design','review')),
  skill      TEXT NOT NULL,
  PRIMARY KEY (request_id, role)
);

CREATE TABLE doc_reviews (                                    -- one run of the doc reviewer on the spec
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  request_id   TEXT NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
  skill        TEXT NOT NULL,                                 -- e.g. elephant-goldfish-doc-reviewer
  status       TEXT NOT NULL DEFAULT 'requested' CHECK (status IN ('requested','done')),
  doc_hash     TEXT,                                          -- spec hash when the review was requested
  verdict      TEXT CHECK (verdict IS NULL OR verdict IN ('approve','revise','blocked')),
  summary      TEXT,
  report       TEXT,                                          -- review report (markdown)
  report_path  TEXT,                                          -- specs/requests/<id>/reviews/review-<n>.md
  requested_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  completed_at TEXT
);

CREATE TABLE review_findings (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  review_id  INTEGER NOT NULL REFERENCES doc_reviews(id) ON DELETE CASCADE,
  severity   TEXT NOT NULL CHECK (severity IN ('blocker','major','minor','nit')),
  section    TEXT,
  finding    TEXT NOT NULL,
  suggestion TEXT,
  status     TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','accepted','rejected','fixed'))
);

-- ===== 4. System architecture (drawn and assessed by the agent; not hand-edited) =====
CREATE TABLE infra_components (
  id         TEXT PRIMARY KEY,
  name       TEXT NOT NULL,
  provider   TEXT,
  version    TEXT,
  updated_on TEXT,
  synced_at  TEXT
);

CREATE TABLE infra_updates (                                  -- synced but not yet applied = "has update"
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  component_id   TEXT NOT NULL REFERENCES infra_components(id) ON DELETE CASCADE,
  new_version    TEXT NOT NULL,
  new_updated_on TEXT,
  change_note    TEXT,
  status         TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','applied','dismissed')),
  fetched_at     TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  applied_at     TEXT
);

CREATE TABLE infra_syncs (
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  at      TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  source  TEXT NOT NULL,
  summary TEXT
);

CREATE TABLE arch_diagrams (
  id         TEXT PRIMARY KEY,
  feature_id TEXT REFERENCES features(id) ON DELETE SET NULL,
  title      TEXT NOT NULL,
  path       TEXT,                                            -- standalone diagram file drawn by a drawing skill
  skill      TEXT,
  version    INTEGER NOT NULL DEFAULT 1,
  hash       TEXT,
  status     TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','active')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE arch_nodes (
  diagram_id TEXT NOT NULL REFERENCES arch_diagrams(id) ON DELETE CASCADE,
  id         TEXT NOT NULL,                                   -- number on the diagram: 1, 2, 3 ...
  name       TEXT NOT NULL,
  descr      TEXT,
  kind       TEXT NOT NULL CHECK (kind IN ('self','infra','external')),
  col        INTEGER NOT NULL DEFAULT 0,
  y          INTEGER NOT NULL DEFAULT 0,
  infra_id   TEXT REFERENCES infra_components(id) ON DELETE SET NULL,
  PRIMARY KEY (diagram_id, id)
);

CREATE TABLE arch_edges (
  diagram_id TEXT NOT NULL,
  src        TEXT NOT NULL,
  dst        TEXT NOT NULL,
  label      TEXT,
  style      TEXT NOT NULL DEFAULT 'solid' CHECK (style IN ('solid','dashed')),
  PRIMARY KEY (diagram_id, src, dst),
  FOREIGN KEY (diagram_id, src) REFERENCES arch_nodes(diagram_id, id) ON DELETE CASCADE,
  FOREIGN KEY (diagram_id, dst) REFERENCES arch_nodes(diagram_id, id) ON DELETE CASCADE
);

CREATE TABLE arch_assessments (                               -- feature <-> architecture assessment
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  feature_id  TEXT NOT NULL REFERENCES features(id) ON DELETE CASCADE,
  diagram_id  TEXT NOT NULL REFERENCES arch_diagrams(id) ON DELETE CASCADE,
  verdict     TEXT NOT NULL CHECK (verdict IN ('ok','ok_optimize','adjust','gap')),
  rationale   TEXT NOT NULL,
  node_ids    TEXT NOT NULL DEFAULT '[]',
  infra_ids   TEXT NOT NULL DEFAULT '[]',
  skill       TEXT,
  assessed_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  stale       INTEGER NOT NULL DEFAULT 0 CHECK (stale IN (0,1)),
  UNIQUE (feature_id, diagram_id)
);

CREATE TABLE arch_assets (                                    -- drawing skills, system-design skills, reference docs
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  kind     TEXT NOT NULL CHECK (kind IN ('drawing_skill','design_skill','reference')),
  name     TEXT NOT NULL,
  path     TEXT NOT NULL UNIQUE,
  hash     TEXT,
  selected INTEGER NOT NULL DEFAULT 0 CHECK (selected IN (0,1)),   -- one selected per skill kind
  note     TEXT
);
