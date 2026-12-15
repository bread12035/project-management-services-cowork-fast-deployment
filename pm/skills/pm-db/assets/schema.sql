-- project database schema (Feature Map + Software Factory); schema_version = 6
PRAGMA foreign_keys = ON;

-- ===== 1. Core tables =====
CREATE TABLE meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);  -- rev (integer, +1 per real change), project_name, schema_version (=6), sample

CREATE TABLE specs (
  id         TEXT PRIMARY KEY,
  kind       TEXT NOT NULL CHECK (kind IN ('plan','openspec','design','other')),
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
CREATE TABLE features (
  id         TEXT PRIMARY KEY CHECK (id GLOB 'F[0-9]*'),    -- F1, F1-3, F1-2-1
  parent_id  TEXT REFERENCES features(id),                  -- hierarchy: epic -> feature -> sub-feature
  title      TEXT NOT NULL,
  summary    TEXT,
  status     TEXT NOT NULL DEFAULT 'todo' CHECK (status IN ('todo','draft','doing','review','done')),
  spec_id    TEXT REFERENCES specs(id),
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
  body         TEXT NOT NULL,
  source_skill TEXT NOT NULL,
  approved     INTEGER NOT NULL DEFAULT 0 CHECK (approved IN (0,1)),
  created_at   TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

-- ===== 3. System architecture (drawn and assessed by the agent; not hand-edited) =====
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

-- ===== 4. Software Factory =====
-- One requirement goes through 8 steps: 1 Requirement Input -> 2 Grill-me -> 3 Acceptance Criteria -> 4 Spec -> 5 Doc Review
--   -> 6 Final Spec (Approve -> Feature Map) -> 7 Architecture + Feature Map (Approve -> expand) -> 8 Job Cards + Timeline.
-- The text output of a step is a file (specs/factory/<R-id>/); the database keeps only path, hash and status.
CREATE TABLE cf_requirements (
  id         TEXT PRIMARY KEY CHECK (id GLOB 'R-[0-9]*'),
  title      TEXT NOT NULL,
  status     TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','done','archived')),
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE cf_steps (
  req_id     TEXT NOT NULL REFERENCES cf_requirements(id) ON DELETE CASCADE,
  step       INTEGER NOT NULL CHECK (step BETWEEN 1 AND 8),
  status     TEXT NOT NULL DEFAULT 'todo' CHECK (status IN ('todo','doing','done','stale')),  -- todo = not done yet; stale = an upstream step changed, redo it
  skills     TEXT NOT NULL DEFAULT '[]',                       -- JSON: skills selected for this step (Step 1 uses none)
  path       TEXT,                                             -- the text output of this step
  hash       TEXT,
  version    INTEGER NOT NULL DEFAULT 0,
  note       TEXT,
  started_at TEXT,
  done_at    TEXT,
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  PRIMARY KEY (req_id, step)
);

CREATE TABLE cf_qa (                                           -- Step 2: grill-me questions and answers
  req_id      TEXT NOT NULL REFERENCES cf_requirements(id) ON DELETE CASCADE,
  seq         INTEGER NOT NULL,
  question    TEXT NOT NULL,
  options     TEXT,                                            -- JSON array
  recommend   TEXT,                                            -- the answer Claude recommends, with the reason
  answer      TEXT,
  status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','answered','skipped')),
  asked_at    TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  answered_at TEXT,
  PRIMARY KEY (req_id, seq)
);

CREATE TABLE cf_criteria (                                     -- Step 3: the feature list from /set-acceptance-criteria (at most 20 per requirement)
  req_id     TEXT NOT NULL REFERENCES cf_requirements(id) ON DELETE CASCADE,
  id         TEXT NOT NULL,                                    -- F01, F02, ... (functional) and S01, S02, ... (system); older rows may still be AC-n
  kind       TEXT NOT NULL CHECK (kind IN ('functional','system')),   -- category 'feature' | 'system' in feature_list.json
  text       TEXT NOT NULL,                                    -- description
  status     TEXT NOT NULL DEFAULT 'proposed' CHECK (status IN ('proposed','confirmed','dropped')),
  steps      TEXT,                                             -- JSON list of check steps (input and expected output)
  checker    TEXT CHECK (checker IS NULL OR checker IN ('code','llm_rubric','human')),
  rubric     TEXT,                                             -- JSON {"pass","fail","unknown"}; only for checker llm_rubric
  source     TEXT,                                             -- JSON list: which of Goal / Context / Constraints the criterion comes from ("from" in feature_list.json)
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  PRIMARY KEY (req_id, id)
);

CREATE TABLE cf_reviews (                                      -- Step 5: Doc Review findings (several rounds)
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  req_id       TEXT NOT NULL REFERENCES cf_requirements(id) ON DELETE CASCADE,
  round        INTEGER NOT NULL DEFAULT 1,
  spec_version INTEGER,                                        -- which version of the spec was reviewed
  severity     TEXT NOT NULL DEFAULT 'should' CHECK (severity IN ('must','should','nit')),
  body         TEXT NOT NULL,
  source_skill TEXT,
  status       TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','adopted','applied','dismissed')),  -- adopted = agreed to change; applied = the spec has been changed
  note         TEXT,
  created_at   TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE cf_links (                                        -- outputs of Steps 6-8 attached to the requirement: feature / diagram / task / spec
  req_id TEXT NOT NULL REFERENCES cf_requirements(id) ON DELETE CASCADE,
  kind   TEXT NOT NULL CHECK (kind IN ('feature','diagram','task','spec')),
  ref    TEXT NOT NULL,
  meta   TEXT,                                                 -- JSON: {"key":"f1","ac":["AC-1"]} etc.
  PRIMARY KEY (req_id, kind, ref)
);

-- ===== 5. Code, Code Review with Eng., Skills Diagnosis =====
CREATE TABLE cf_code_runs (                                    -- one development run of one leaf feature
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  req_id            TEXT NOT NULL REFERENCES cf_requirements(id) ON DELETE CASCADE,
  feature_id        TEXT NOT NULL REFERENCES features(id),
  repo              TEXT NOT NULL,
  status            TEXT NOT NULL DEFAULT 'running' CHECK (status IN ('running','passed')),
  results           TEXT,                                      -- JSON: tests, coverage, semgrep, security, failure_items (self-reported)
  verification_path TEXT,                                      -- path inside the repo of the verification document
  started_at        TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  finished_at       TEXT
);
CREATE UNIQUE INDEX ux_code_running ON cf_code_runs(feature_id) WHERE status = 'running';

CREATE TABLE cf_walkthroughs (                                 -- Code Review with Eng.: one codebase walkthrough per scope
  scope       TEXT PRIMARY KEY,
  path        TEXT NOT NULL,                                   -- specs/walkthroughs/<scope>.md
  hash        TEXT,
  version     INTEGER NOT NULL DEFAULT 0,
  repo        TEXT,
  repo_commit TEXT,
  updated_at  TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE cf_skill_diagnoses (                              -- Skills Diagnosis: one row per diagnosis; the original skill is never modified
  id             TEXT PRIMARY KEY CHECK (id GLOB 'SD-[0-9]*'),
  name           TEXT NOT NULL,
  source_hash    TEXT,
  diagnosis_hash TEXT,
  path           TEXT NOT NULL,                                -- specs/skill-diagnoses/<id>/
  created_at     TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE cf_red_team (                                     -- Red Team & Error Analysis: one row per red-team run; the attack tests run in the target repo
  id            TEXT PRIMARY KEY CHECK (id GLOB 'RT-[0-9]*'),
  scope         TEXT NOT NULL,                                 -- a feature id such as F1-2, or project
  repo          TEXT,
  repo_commit   TEXT,
  total         INTEGER NOT NULL CHECK (total >= 1),           -- attack tests run (self-reported by the agent)
  failed        INTEGER NOT NULL CHECK (failed >= 0 AND failed <= total),
  test_command  TEXT NOT NULL,
  failure_types TEXT,                                          -- JSON [{"name":..., "count":...}] from the failure taxonomy
  reruns        TEXT NOT NULL DEFAULT '[]',                    -- JSON [{"at":..., "total":..., "failed":...}] regression re-runs after fixes
  report_path   TEXT NOT NULL,                                 -- specs/red-team/<id>/report.md
  report_hash   TEXT,
  cases_path    TEXT,                                          -- specs/red-team/<id>/fail_cases.json when there were failures
  created_at    TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE cf_debug_logs (                                   -- Error Analysis, Debug with Log: one pasted log and its cause analysis
  id            TEXT PRIMARY KEY CHECK (id GLOB 'DL-[0-9]*'),
  title         TEXT NOT NULL,
  repo          TEXT,
  repo_commit   TEXT,
  log_path      TEXT NOT NULL,                                 -- specs/debug/<id>/log.txt (git-ignored: a log may hold secrets)
  log_hash      TEXT,
  log_chars     INTEGER NOT NULL,
  cause         TEXT,                                          -- one-line root cause, set when the analysis is saved
  analysis_path TEXT,                                          -- specs/debug/<id>/analysis.md
  analysis_hash TEXT,
  created_at    TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  analyzed_at   TEXT
);

CREATE TABLE cf_comparisons (                                  -- Error Analysis, Comparison Test: the report of one A/B comparison (the work happens in the chat)
  id            TEXT PRIMARY KEY CHECK (id GLOB 'CP-[0-9]*'),
  title         TEXT NOT NULL,
  repo          TEXT,
  repo_commit   TEXT,
  status        TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','final')),
  verdict       TEXT,                                          -- one-line outcome, required for final
  report_path   TEXT NOT NULL,                                 -- specs/comparisons/<id>/report.md
  report_hash   TEXT,
  version       INTEGER NOT NULL DEFAULT 1,
  created_at    TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  updated_at    TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
