-- 專案資料庫 schema（Requirements v2.2 第 5.1–5.5 節＋Coding Factory 5.6 節）；schema_version = 3
PRAGMA foreign_keys = ON;

-- ===== 5.1 核心表 =====
CREATE TABLE meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);  -- rev（整數，每個 transaction +1）、project_name、schema_version（=2）

CREATE TABLE specs (
  id         TEXT PRIMARY KEY,
  kind       TEXT NOT NULL CHECK (kind IN ('plan','openspec','design','other')),
  path       TEXT NOT NULL,
  status     TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','active','done','superseded')),
  version    INTEGER NOT NULL DEFAULT 1,
  hash       TEXT,
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);  -- status：active = 畫面上的「已核准」

CREATE TABLE tasks (
  id            TEXT PRIMARY KEY CHECK (id GLOB 'T-[0-9]*'),
  title         TEXT NOT NULL,
  stage         TEXT NOT NULL CHECK (stage IN ('需求','設計','開發','Refactor','測試','驗證')),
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

CREATE TABLE design_advice (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  task_id      TEXT REFERENCES tasks(id) ON DELETE SET NULL,
  spec_id      TEXT REFERENCES specs(id) ON DELETE SET NULL,
  body         TEXT NOT NULL,
  source_skill TEXT NOT NULL,
  approved     INTEGER NOT NULL DEFAULT 0 CHECK (approved IN (0,1)),
  created_at   TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE events (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  entity   TEXT,                       -- T-106、F1-3、D1、review:3 …
  at       TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  who      TEXT NOT NULL,
  kind     TEXT NOT NULL,              -- 與 op 名稱相同，如 task.set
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

-- ===== 5.2 需求 DAG 與歷史 =====
CREATE TABLE features (
  id         TEXT PRIMARY KEY CHECK (id GLOB 'F[0-9]*'),   -- F1、F1-3、F1-2-1
  title      TEXT NOT NULL,
  summary    TEXT,
  status     TEXT NOT NULL DEFAULT 'todo' CHECK (status IN ('todo','draft','doing','review','done')),
  spec_id    TEXT REFERENCES specs(id),
  created_by TEXT,                                          -- manual 或 SDD session id
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE feature_edges (          -- 箭頭 src → dst：dst 由 src 延伸，或 dst 要等 src
  src TEXT NOT NULL REFERENCES features(id) ON DELETE CASCADE,
  dst TEXT NOT NULL REFERENCES features(id) ON DELETE CASCADE,
  PRIMARY KEY (src, dst),
  CHECK (src <> dst)
);

CREATE TABLE feature_tasks (
  feature_id TEXT NOT NULL REFERENCES features(id) ON DELETE CASCADE,
  task_id    TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  PRIMARY KEY (feature_id, task_id)
);

CREATE TABLE dag_commits (
  id            TEXT PRIMARY KEY CHECK (id GLOB 'C-[0-9]*'),
  parent        TEXT REFERENCES dag_commits(id),            -- 只有第一個 commit 為 NULL；其餘必須接在最新的 commit 後
  title         TEXT NOT NULL,
  note          TEXT,
  who           TEXT NOT NULL,
  session_id    TEXT,
  tag           TEXT,                                       -- 版本快照名稱，如 v0.3
  snapshot      TEXT NOT NULL,                              -- 當下完整 DAG 的正規化 JSON
  snapshot_hash TEXT NOT NULL,
  at            TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE UNIQUE INDEX ux_dag_tag    ON dag_commits(tag) WHERE tag IS NOT NULL;
CREATE UNIQUE INDEX ux_dag_parent ON dag_commits(parent) WHERE parent IS NOT NULL;   -- 一個 commit 只能有一個子 commit → 歷史是一條線
CREATE UNIQUE INDEX ux_dag_root   ON dag_commits((parent IS NULL)) WHERE parent IS NULL;  -- 只能有一個起點

-- ===== 5.3 SDD Session =====
CREATE TABLE sdd_sessions (
  id         TEXT PRIMARY KEY,                               -- sdd-2026-12-07-a
  feature_id TEXT REFERENCES features(id),
  task_id    TEXT REFERENCES tasks(id),
  status     TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','paused','finished','abandoned')),
  stage      TEXT NOT NULL DEFAULT 'requirement'
             CHECK (stage IN ('requirement','spec','design','tasks','impl','verify')),
  workdir    TEXT,
  runner     TEXT NOT NULL DEFAULT 'cowork' CHECK (runner IN ('cowork','code')),
  q_total    INTEGER,                                        -- 預估題數
  started_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  ended_at   TEXT
);

CREATE TABLE sdd_skills (
  session_id TEXT NOT NULL REFERENCES sdd_sessions(id) ON DELETE CASCADE,
  skill      TEXT NOT NULL,
  injected   INTEGER NOT NULL DEFAULT 0 CHECK (injected IN (0,1)),
  phase      TEXT,
  PRIMARY KEY (session_id, skill)
);

CREATE TABLE sdd_questions (
  session_id  TEXT NOT NULL REFERENCES sdd_sessions(id) ON DELETE CASCADE,
  seq         INTEGER NOT NULL,
  skill       TEXT NOT NULL DEFAULT 'grill-me',
  question    TEXT NOT NULL,
  options     TEXT,                                          -- JSON 陣列
  answer      TEXT,
  status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','answered','skipped')),
  asked_at    TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  answered_at TEXT,
  PRIMARY KEY (session_id, seq)
);

CREATE TABLE sdd_items (                                     -- 需求整理：目標／已決定／還沒問清楚
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT NOT NULL REFERENCES sdd_sessions(id) ON DELETE CASCADE,
  feature_id TEXT REFERENCES features(id),
  kind       TEXT NOT NULL CHECK (kind IN ('goal','decision','open')),
  text       TEXT NOT NULL,
  from_seq   INTEGER,
  status     TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','resolved','dropped')),
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE sdd_proposals (                                 -- 準備寫進 DAG 的子需求草案
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT NOT NULL REFERENCES sdd_sessions(id) ON DELETE CASCADE,
  temp_id    TEXT NOT NULL,                                  -- 如 F1-3-1
  title      TEXT NOT NULL,
  summary    TEXT,
  parent_ids TEXT NOT NULL,                                  -- JSON 陣列：上游 feature
  status     TEXT NOT NULL DEFAULT 'proposed' CHECK (status IN ('proposed','accepted','rejected')),
  UNIQUE (session_id, temp_id)
);

-- ===== 5.4 系統架構 =====
CREATE TABLE infra_components (
  id         TEXT PRIMARY KEY,
  name       TEXT NOT NULL,
  provider   TEXT,
  version    TEXT,
  updated_on TEXT,
  synced_at  TEXT
);

CREATE TABLE infra_updates (                                 -- 同步進來、尚未套用的變動 =「有更新」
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
  path       TEXT,                                           -- 技能繪製的獨立圖檔
  skill      TEXT,
  version    INTEGER NOT NULL DEFAULT 1,
  hash       TEXT,
  status     TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','active')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE arch_nodes (
  diagram_id TEXT NOT NULL REFERENCES arch_diagrams(id) ON DELETE CASCADE,
  id         TEXT NOT NULL,                                  -- 圖上的編號 1、2、3…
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

CREATE TABLE arch_assessments (                              -- 需求對應評估
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  feature_id  TEXT NOT NULL REFERENCES features(id) ON DELETE CASCADE,
  diagram_id  TEXT NOT NULL REFERENCES arch_diagrams(id) ON DELETE CASCADE,
  verdict     TEXT NOT NULL CHECK (verdict IN ('ok','ok_optimize','adjust','gap')),
  rationale   TEXT NOT NULL,
  node_ids    TEXT NOT NULL DEFAULT '[]',                    -- JSON：對應的圖上方塊
  infra_ids   TEXT NOT NULL DEFAULT '[]',                    -- JSON：評估時依據的 infra 元件
  skill       TEXT,
  assessed_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  stale       INTEGER NOT NULL DEFAULT 0 CHECK (stale IN (0,1)),
  UNIQUE (feature_id, diagram_id)
);

CREATE TABLE arch_assets (                                   -- 使用者放進來的畫圖技能與參考文件
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  kind    TEXT NOT NULL CHECK (kind IN ('skill','reference')),
  name    TEXT NOT NULL,
  path    TEXT NOT NULL UNIQUE,
  hash    TEXT,
  mounted INTEGER NOT NULL DEFAULT 1 CHECK (mounted IN (0,1)),
  note    TEXT
);

-- ===== 5.5 Dreaming =====
CREATE TABLE dream_jobs (
  id          TEXT PRIMARY KEY CHECK (id IN ('D1','D2')),    -- D1 抽取筆記、D2 整理 wiki
  name        TEXT NOT NULL,
  cron        TEXT NOT NULL,                                 -- 顯示用，如「每天 02:00」
  enabled     INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0,1)),
  owner       TEXT,
  scope       TEXT,                                          -- JSON：讀取範圍
  out_dir     TEXT,
  external_id TEXT                                           -- Cowork 排程任務的 id（若有建立）
);

CREATE TABLE dream_runs (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  job_id      TEXT NOT NULL REFERENCES dream_jobs(id),
  started_at  TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  finished_at TEXT,
  status      TEXT NOT NULL DEFAULT 'running' CHECK (status IN ('running','success','failed')),
  stats       TEXT,                                          -- JSON：讀幾段、產出幾則…
  note        TEXT
);

CREATE TABLE notes (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  path        TEXT NOT NULL UNIQUE,
  title       TEXT NOT NULL,
  day         TEXT,
  source_kind TEXT NOT NULL CHECK (source_kind IN ('chat','folder','sdd','task','manual')),
  source_ref  TEXT,
  counts      TEXT,                                          -- JSON：{"decision":2,"concept":1}
  status      TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','merged','dropped')),
  hash        TEXT,
  run_id      INTEGER REFERENCES dream_runs(id)
);

CREATE TABLE wiki_pages (
  path       TEXT PRIMARY KEY,
  title      TEXT NOT NULL,
  status     TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','approved','stale')),
  version    INTEGER NOT NULL DEFAULT 1,
  hash       TEXT,
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE wiki_reviews (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  page_path     TEXT NOT NULL,
  kind          TEXT NOT NULL CHECK (kind IN ('new','update')),
  proposed_path TEXT NOT NULL,                               -- dreaming/review/ 內的提案檔
  summary       TEXT,
  diff          TEXT,
  source_notes  TEXT NOT NULL DEFAULT '[]',                  -- JSON：note id 陣列
  confidence    TEXT NOT NULL CHECK (confidence IN ('high','mid','low')),
  conflict      INTEGER NOT NULL DEFAULT 0 CHECK (conflict IN (0,1)),
  status        TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected')),
  resolution    TEXT CHECK (resolution IS NULL OR resolution IN ('keep_new','keep_old','merged_manually')),
  run_id        INTEGER REFERENCES dream_runs(id),
  decided_at    TEXT,
  decided_by    TEXT,
  created_at    TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE domain_knowledge (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  name        TEXT NOT NULL,
  version     INTEGER NOT NULL,
  path        TEXT NOT NULL,
  status      TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','approved')),
  covers      TEXT,                                          -- JSON：{"notes":18,"pages":9}
  hash        TEXT,
  approved_at TEXT,
  UNIQUE (name, version)
);

-- ===== 5.6 Coding Factory 流程（schema v3）=====
-- 一個「需求」走 8 個步驟：1 需求輸入 → 2 Grill-me → 3 Acceptance Criteria → 4 Spec → 5 Review
--                          → 6 Final Spec（Approve → Feature Map）→ 7 Architecture＋Feature Map（Approve → 展開）
--                          → 8 Job Card＋Timeline。步驟的文字產出放檔案（specs/factory/<R-id>/），這裡只記路徑、hash、狀態。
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
  status     TEXT NOT NULL DEFAULT 'todo' CHECK (status IN ('todo','doing','done','stale')),  -- todo = 尚未完成；stale = 上游改了，要重做
  skills     TEXT NOT NULL DEFAULT '[]',                       -- JSON：這個步驟選用的 skills
  path       TEXT,                                             -- 這個步驟的文字產出
  hash       TEXT,
  version    INTEGER NOT NULL DEFAULT 0,
  note       TEXT,
  started_at TEXT,
  done_at    TEXT,
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  PRIMARY KEY (req_id, step)
);

CREATE TABLE cf_qa (                                           -- 步驟 2：grill-me 問答
  req_id      TEXT NOT NULL REFERENCES cf_requirements(id) ON DELETE CASCADE,
  seq         INTEGER NOT NULL,
  question    TEXT NOT NULL,
  options     TEXT,                                            -- JSON 陣列
  recommend   TEXT,                                            -- Claude 建議的答案與理由
  answer      TEXT,
  status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','answered','skipped')),
  asked_at    TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  answered_at TEXT,
  PRIMARY KEY (req_id, seq)
);

CREATE TABLE cf_criteria (                                     -- 步驟 3：/set-acceptance-criteria 產生的 feature list（每個需求最多 20 條）
  req_id     TEXT NOT NULL REFERENCES cf_requirements(id) ON DELETE CASCADE,
  id         TEXT NOT NULL,                                    -- AC-1、AC-2…
  kind       TEXT NOT NULL CHECK (kind IN ('functional','system')),
  text       TEXT NOT NULL,
  status     TEXT NOT NULL DEFAULT 'proposed' CHECK (status IN ('proposed','confirmed','dropped')),
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  PRIMARY KEY (req_id, id)
);

CREATE TABLE cf_reviews (                                      -- 步驟 5：review 建議（可多輪）
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  req_id       TEXT NOT NULL REFERENCES cf_requirements(id) ON DELETE CASCADE,
  round        INTEGER NOT NULL DEFAULT 1,
  spec_version INTEGER,                                        -- 審的是 spec 的第幾版
  severity     TEXT NOT NULL DEFAULT 'should' CHECK (severity IN ('must','should','nit')),
  body         TEXT NOT NULL,
  source_skill TEXT,
  status       TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','adopted','applied','dismissed')),  -- adopted＝同意要改；applied＝spec 已改
  note         TEXT,
  created_at   TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE cf_links (                                        -- 步驟 6–8 的產出掛回這個需求：feature／diagram／task／spec
  req_id TEXT NOT NULL REFERENCES cf_requirements(id) ON DELETE CASCADE,
  kind   TEXT NOT NULL CHECK (kind IN ('feature','diagram','task','spec')),
  ref    TEXT NOT NULL,
  meta   TEXT,                                                 -- JSON：{"key":"f1","ac":["AC-1"]} 等
  PRIMARY KEY (req_id, kind, ref)
);
