BEGIN TRANSACTION;
CREATE TABLE applied_batches (
  batch_id   TEXT PRIMARY KEY,
  base_rev   INTEGER,
  rev_after  INTEGER NOT NULL,
  applied_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  summary    TEXT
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
INSERT INTO "arch_assessments" VALUES(1,'F1-3','arch-f1','ok_optimize','The internal MQ had no delayed messages, so a retry table of our own was chosen, matching the decision in the retry-idempotency spec. MQ v3.2 adds delayed messages; consider switching.','["5", "6"]','["mq"]','plan-system-design','2026-12-07 09:00:00',0);
INSERT INTO "arch_assessments" VALUES(2,'F2-1','arch-f1','ok','The order and the outbox row are written in one database transaction; the current database supports this.','["1", "2", "3"]','[]','plan-system-design','2026-12-07 09:00:00',0);
INSERT INTO "arch_assessments" VALUES(3,'F1-2','arch-f1','adjust','The gateway moves from v1.4 to v2.0 with a different token flow; the worker must change with it.','["9"]','["slack-gw"]','plan-system-design','2026-12-07 09:00:00',0);
INSERT INTO "arch_assessments" VALUES(4,'F4','arch-f1','gap','Metrics must use the platform''s format, and alert rules must be requested from SRE; nobody owns this yet.','["7"]','["monitor"]','plan-system-design','2026-12-07 09:00:00',0);
CREATE TABLE arch_assets (                                    -- drawing skills, system-design skills, reference docs
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  kind     TEXT NOT NULL CHECK (kind IN ('drawing_skill','design_skill','reference')),
  name     TEXT NOT NULL,
  path     TEXT NOT NULL UNIQUE,
  hash     TEXT,
  selected INTEGER NOT NULL DEFAULT 0 CHECK (selected IN (0,1)),   -- one selected per skill kind
  note     TEXT
);
INSERT INTO "arch_assets" VALUES(1,'drawing_skill','diagram-design','arch/skills/diagram-design/SKILL.md','1f2df66c',1,'Architecture, flow and sequence diagrams as editable files');
INSERT INTO "arch_assets" VALUES(2,'drawing_skill','flow-chart-drawing','arch/skills/flow-chart-drawing/SKILL.md','66219fe8',0,'Grid flow charts: steps on X, environment and owner lanes on Y');
INSERT INTO "arch_assets" VALUES(3,'drawing_skill','tmic-handover-flow-drawing','arch/skills/tmic-handover-flow-drawing/SKILL.md','f5fb53ae',0,'Cross-boundary handover flows: zones, numbered paths, dashed lookups');
INSERT INTO "arch_assets" VALUES(4,'design_skill','plan-system-design','arch/skills/plan-system-design/SKILL.md','1fb97847',1,'Deep modules, seams, locks, caching, outbox, saga, scheduling, authN/authZ');
INSERT INTO "arch_assets" VALUES(5,'design_skill','ryan-coding-skills','arch/skills/ryan-coding-skills/SKILL.md','d1331846',0,'Five-stage coding flow; its design stage can also drive the architecture');
INSERT INTO "arch_assets" VALUES(6,'reference','Company infra catalog','arch/reference/infra-catalog.json','6abbd0ec',1,'Components and limits provided internally');
INSERT INTO "arch_assets" VALUES(7,'reference','Architecture pattern list','arch/reference/patterns.md','32472ad5',1,'Outbox, Saga, retry, scheduling');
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
INSERT INTO "arch_diagrams" VALUES('arch-f1','F1','F1 Notification delivery · system architecture',NULL,'diagram-design',1,NULL,'active','2026-12-07 09:00:00');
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
INSERT INTO "arch_edges" VALUES('arch-f1','1','2','same transaction','solid');
INSERT INTO "arch_edges" VALUES('arch-f1','2','3','poll','solid');
INSERT INTO "arch_edges" VALUES('arch-f1','3','4','publish','solid');
INSERT INTO "arch_edges" VALUES('arch-f1','4','5','consume','solid');
INSERT INTO "arch_edges" VALUES('arch-f1','5','8',NULL,'solid');
INSERT INTO "arch_edges" VALUES('arch-f1','5','9',NULL,'solid');
INSERT INTO "arch_edges" VALUES('arch-f1','8','10','send','solid');
INSERT INTO "arch_edges" VALUES('arch-f1','9','11','send','solid');
INSERT INTO "arch_edges" VALUES('arch-f1','5','7','metrics','solid');
INSERT INTO "arch_edges" VALUES('arch-f1','5','6','failure','dashed');
INSERT INTO "arch_edges" VALUES('arch-f1','6','5','retry <= 3 times','dashed');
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
INSERT INTO "arch_nodes" VALUES('arch-f1','1','Order API','Ours · places orders','self',0,110,NULL);
INSERT INTO "arch_nodes" VALUES('arch-f1','2','Outbox table','Ours · same-transaction write','self',0,240,NULL);
INSERT INTO "arch_nodes" VALUES('arch-f1','3','Outbox relay','Ours · polls and publishes','self',0,370,NULL);
INSERT INTO "arch_nodes" VALUES('arch-f1','4','Internal MQ','Company · event bus','infra',1,370,'mq');
INSERT INTO "arch_nodes" VALUES('arch-f1','5','Notify worker','Ours · consumes and sends','self',2,370,NULL);
INSERT INTO "arch_nodes" VALUES('arch-f1','6','Retry table','Ours · failed sends','self',2,520,NULL);
INSERT INTO "arch_nodes" VALUES('arch-f1','7','Monitoring platform','Company · metrics and alerts','infra',2,220,'monitor');
INSERT INTO "arch_nodes" VALUES('arch-f1','8','SMTP relay','Company · sends email','infra',3,290,'smtp');
INSERT INTO "arch_nodes" VALUES('arch-f1','9','Slack gateway','Company · forwards to Slack','infra',3,450,'slack-gw');
INSERT INTO "arch_nodes" VALUES('arch-f1','10','Email recipient','External','external',4,290,NULL);
INSERT INTO "arch_nodes" VALUES('arch-f1','11','Slack workspace','External','external',4,450,NULL);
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
CREATE TABLE cf_criteria (                                     -- Step 3: the feature list from /set-acceptance-criteria (at most 20 per requirement)
  req_id     TEXT NOT NULL REFERENCES cf_requirements(id) ON DELETE CASCADE,
  id         TEXT NOT NULL,                                    -- AC-1, AC-2, ...
  kind       TEXT NOT NULL CHECK (kind IN ('functional','system')),
  text       TEXT NOT NULL,
  status     TEXT NOT NULL DEFAULT 'proposed' CHECK (status IN ('proposed','confirmed','dropped')),
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  PRIMARY KEY (req_id, id)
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
CREATE TABLE cf_links (                                        -- outputs of Steps 6-8 attached to the requirement: feature / diagram / task / spec
  req_id TEXT NOT NULL REFERENCES cf_requirements(id) ON DELETE CASCADE,
  kind   TEXT NOT NULL CHECK (kind IN ('feature','diagram','task','spec')),
  ref    TEXT NOT NULL,
  meta   TEXT,                                                 -- JSON: {"key":"f1","ac":["AC-1"]} etc.
  PRIMARY KEY (req_id, kind, ref)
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
CREATE TABLE cf_requirements (
  id         TEXT PRIMARY KEY CHECK (id GLOB 'R-[0-9]*'),
  title      TEXT NOT NULL,
  status     TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','done','archived')),
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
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
CREATE TABLE cf_skill_diagnoses (                              -- Skills Diagnosis: one row per diagnosis; the original skill is never modified
  id             TEXT PRIMARY KEY CHECK (id GLOB 'SD-[0-9]*'),
  name           TEXT NOT NULL,
  source_hash    TEXT,
  diagnosis_hash TEXT,
  path           TEXT NOT NULL,                                -- specs/skill-diagnoses/<id>/
  created_at     TEXT NOT NULL DEFAULT (datetime('now','localtime'))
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
CREATE TABLE cf_walkthroughs (                                 -- Code Review with Eng.: one codebase walkthrough per scope
  scope       TEXT PRIMARY KEY,
  path        TEXT NOT NULL,                                   -- specs/walkthroughs/<scope>.md
  hash        TEXT,
  version     INTEGER NOT NULL DEFAULT 0,
  repo        TEXT,
  repo_commit TEXT,
  updated_at  TEXT NOT NULL DEFAULT (datetime('now','localtime'))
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
INSERT INTO "design_advice" VALUES(1,'T-103',NULL,'Outbox pattern: write the order and its notification in one transaction, so a successful order never loses its notification.','plan-system-design',0,'2026-12-07 09:00:00');
INSERT INTO "design_advice" VALUES(2,'T-107','refactor-notify','Deep module: expose only send() and hide the channel details inside, so adding a channel never touches callers.','plan-system-design',0,'2026-12-07 09:00:00');
INSERT INTO "design_advice" VALUES(3,'T-106','retry-idempotency','Idempotency key: every notification carries a notification_id; retries de-duplicate on it, so no second message is sent.','plan-system-design',0,'2026-12-07 09:00:00');
INSERT INTO "design_advice" VALUES(4,'T-106','retry-idempotency','Keep the retry table small: index on (next_attempt_at) and delete rows after the final state, or the worker scan slows down.','plan-system-design',0,'2026-12-07 09:00:00');
CREATE TABLE events (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  entity   TEXT,                       -- T-106, F1-3, REQ-1, review:3 ...
  at       TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  who      TEXT NOT NULL,
  kind     TEXT NOT NULL,              -- same as the op name, e.g. task.set
  note     TEXT,
  batch_id TEXT
);
INSERT INTO "events" VALUES(1,'T-101','2026-11-26 17:00:00','You','task.set','status: doing -> done (sample data)',NULL);
INSERT INTO "events" VALUES(2,'T-102','2026-12-02 17:00:00','You','task.set','status: doing -> done (sample data)',NULL);
INSERT INTO "events" VALUES(3,'T-103','2026-12-05 11:00:00','Claude','task.set','approval: none -> pending (sample data)',NULL);
INSERT INTO "events" VALUES(4,'T-105','2026-12-06 15:00:00','You','task.set','handoff_to: None -> Colleague A (sample data)',NULL);
CREATE TABLE feature_deps (                                   -- "feature depends on feature" (build order)
  feature_id TEXT NOT NULL REFERENCES features(id) ON DELETE CASCADE,
  depends_on TEXT NOT NULL REFERENCES features(id) ON DELETE CASCADE,
  PRIMARY KEY (feature_id, depends_on),
  CHECK (feature_id <> depends_on)
);
INSERT INTO "feature_deps" VALUES('F1-3','F1-1');
INSERT INTO "feature_deps" VALUES('F1-3','F1-2');
INSERT INTO "feature_deps" VALUES('F1-3','F2-1');
INSERT INTO "feature_deps" VALUES('F2-2','F2-1');
INSERT INTO "feature_deps" VALUES('F4','F1-3');
INSERT INTO "feature_deps" VALUES('F4','F2-2');
CREATE TABLE feature_tasks (
  feature_id TEXT NOT NULL REFERENCES features(id) ON DELETE CASCADE,
  task_id    TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  PRIMARY KEY (feature_id, task_id)
);
INSERT INTO "feature_tasks" VALUES('F1-1','T-102');
INSERT INTO "feature_tasks" VALUES('F1-2','T-105');
INSERT INTO "feature_tasks" VALUES('F2-1','T-103');
INSERT INTO "feature_tasks" VALUES('F2-1','T-104');
INSERT INTO "feature_tasks" VALUES('F1-3','T-106');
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
INSERT INTO "features" VALUES('F1',NULL,'Notification delivery','When an order changes state, deliver a notification to the channel the user chose.','doing',NULL,'sample','2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "features" VALUES('F2',NULL,'Order event bus','The order and its notification are written in one transaction, then an event is published.','doing',NULL,'sample','2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "features" VALUES('F3',NULL,'Notification templates','Message templates and their variables.','todo',NULL,'sample','2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "features" VALUES('F4',NULL,'Monitoring and alerts','Metrics and alerting for delivery health.','todo',NULL,'sample','2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "features" VALUES('F1-1','F1','Email channel','Sent through the company SMTP relay.','done','notify-api','sample','2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "features" VALUES('F1-2','F1','Slack channel','Track Slack rate limits and resends on their own.','doing',NULL,'sample','2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "features" VALUES('F1-3','F1','Retry and idempotency','Failed sends are retried up to 3 times; a retry never produces a second message.','draft','retry-idempotency','sample','2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "features" VALUES('F1-2-1','F1-2','Slack channel routing','Route Slack messages to different channels by order type.','draft',NULL,'sample','2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "features" VALUES('F2-1','F2','Outbox write','Order and outbox rows are written in one database transaction.','review',NULL,'sample','2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "features" VALUES('F2-2','F2','Event replay',NULL,'todo',NULL,'sample','2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "features" VALUES('F3-1','F3','Multi-language',NULL,'todo',NULL,'sample','2026-12-07 09:00:00','2026-12-07 09:00:00');
CREATE TABLE infra_components (
  id         TEXT PRIMARY KEY,
  name       TEXT NOT NULL,
  provider   TEXT,
  version    TEXT,
  updated_on TEXT,
  synced_at  TEXT
);
INSERT INTO "infra_components" VALUES('mq','Internal MQ','Platform team','v3.1','2026-11-10','2026-12-05 09:00:00');
INSERT INTO "infra_components" VALUES('slack-gw','Slack gateway','Platform team','v1.4','2026-11-05','2026-12-05 09:00:00');
INSERT INTO "infra_components" VALUES('smtp','SMTP relay','IT','v2.0','2026-11-18','2026-12-05 09:00:00');
INSERT INTO "infra_components" VALUES('vault','Secret vault','Security','v5','2026-10-30','2026-12-05 09:00:00');
INSERT INTO "infra_components" VALUES('monitor','Monitoring platform','SRE','v4.1','2026-11-22','2026-12-05 09:00:00');
CREATE TABLE infra_syncs (
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  at      TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  source  TEXT NOT NULL,
  summary TEXT
);
INSERT INTO "infra_syncs" VALUES(1,'2026-12-05 09:00:00','arch/reference/infra-catalog.json','sample data: 2 updates pending');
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
INSERT INTO "infra_updates" VALUES(1,'mq','v3.2','2026-12-03','Adds delayed messages','pending','2026-12-05 09:00:00',NULL);
INSERT INTO "infra_updates" VALUES(2,'slack-gw','v2.0','2026-12-05','New token flow','pending','2026-12-05 09:00:00',NULL);
CREATE TABLE meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
INSERT INTO "meta" VALUES('rev','0');
INSERT INTO "meta" VALUES('project_name','實作優化');
INSERT INTO "meta" VALUES('schema_version','6');
INSERT INTO "meta" VALUES('sample','1');
CREATE TABLE specs (
  id         TEXT PRIMARY KEY,
  kind       TEXT NOT NULL CHECK (kind IN ('plan','openspec','design','other')),
  path       TEXT NOT NULL,
  status     TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','active','done','superseded')),
  version    INTEGER NOT NULL DEFAULT 1,
  hash       TEXT,
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
INSERT INTO "specs" VALUES('notify-api','openspec','specs/openspec/notify-api/spec.md','active',1,'b7b076d0','2026-12-07 09:00:00');
INSERT INTO "specs" VALUES('refactor-notify','openspec','specs/openspec/refactor-notify/spec.md','draft',1,'886460e9','2026-12-07 09:00:00');
INSERT INTO "specs" VALUES('retry-idempotency','openspec','specs/openspec/retry-idempotency/spec.md','draft',1,'9fc92df3','2026-12-07 09:00:00');
CREATE TABLE task_deps (
  task_id    TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  depends_on TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  PRIMARY KEY (task_id, depends_on),
  CHECK (task_id <> depends_on)
);
INSERT INTO "task_deps" VALUES('T-102','T-101');
INSERT INTO "task_deps" VALUES('T-103','T-102');
INSERT INTO "task_deps" VALUES('T-104','T-102');
INSERT INTO "task_deps" VALUES('T-105','T-102');
INSERT INTO "task_deps" VALUES('T-106','T-104');
INSERT INTO "task_deps" VALUES('T-107','T-103');
INSERT INTO "task_deps" VALUES('T-108','T-105');
INSERT INTO "task_deps" VALUES('T-109','T-105');
INSERT INTO "task_deps" VALUES('T-110','T-109');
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
INSERT INTO "tasks" VALUES('T-101','Request intake and Grill-me clarification','Requirements','done','You + Claude',NULL,NULL,'2026-11-24','2026-11-26',100,NULL,'none',NULL,NULL,'none',NULL,'2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "tasks" VALUES('T-102','OpenSpec: notification API spec','Requirements','done','You + Claude',NULL,'notify-api','2026-11-27','2026-12-02',100,NULL,'none',NULL,NULL,'none',NULL,'2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "tasks" VALUES('T-103','System design: Outbox and event bus','Design','review','Claude','plan-system-design',NULL,'2026-12-03','2026-12-09',80,NULL,'pending','2026-12-05',NULL,'none',NULL,'2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "tasks" VALUES('T-104','SQLite schema and migrations','Build','doing','You',NULL,'notify-api','2026-12-04','2026-12-11',50,NULL,'none',NULL,NULL,'none',NULL,'2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "tasks" VALUES('T-105','Notification sender module','Build','doing','Claude',NULL,'notify-api','2026-12-04','2026-12-17',25,NULL,'none',NULL,'Colleague A','pending',NULL,'2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "tasks" VALUES('T-106','Retry and idempotency handling','Build','todo','Claude',NULL,'retry-idempotency','2026-12-14','2026-12-18',0,NULL,'none',NULL,NULL,'none',NULL,'2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "tasks" VALUES('T-107','Split the legacy NotifyManager','Refactor','todo','Claude','plan-system-design','refactor-notify','2026-12-17','2026-12-24',0,NULL,'none',NULL,NULL,'none',NULL,'2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "tasks" VALUES('T-108','Unit tests and requirement coverage','Test','todo','Claude',NULL,NULL,'2026-12-18','2026-12-24',0,NULL,'none',NULL,NULL,'none',NULL,'2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "tasks" VALUES('T-109','Semgrep scan and security review','Verify','backlog','Claude','code-sanity-security-check',NULL,'2026-12-22','2026-12-25',0,NULL,'none',NULL,NULL,'none',NULL,'2026-12-07 09:00:00','2026-12-07 09:00:00');
INSERT INTO "tasks" VALUES('T-110','Verification report verification.md','Verify','backlog','You',NULL,NULL,'2026-12-28','2026-12-31',0,NULL,'none',NULL,NULL,'none',NULL,'2026-12-07 09:00:00','2026-12-07 09:00:00');
CREATE TRIGGER trg_tasks_updated AFTER UPDATE ON tasks
WHEN NEW.updated_at = OLD.updated_at
BEGIN
  UPDATE tasks SET updated_at = datetime('now','localtime') WHERE id = NEW.id;
END;
CREATE UNIQUE INDEX ux_code_running ON cf_code_runs(feature_id) WHERE status = 'running';
DELETE FROM "sqlite_sequence";
INSERT INTO "sqlite_sequence" VALUES('design_advice',4);
INSERT INTO "sqlite_sequence" VALUES('infra_updates',2);
INSERT INTO "sqlite_sequence" VALUES('infra_syncs',1);
INSERT INTO "sqlite_sequence" VALUES('arch_assessments',4);
INSERT INTO "sqlite_sequence" VALUES('arch_assets',7);
INSERT INTO "sqlite_sequence" VALUES('events',4);
COMMIT;
