# Schema 摘要

| 表 | 用途 | 重點 |
|---|---|---|
| `meta` | `rev`、`schema_version`、`plan_hash` | rev 只在有實際變更時 +1 |
| `tasks` | 任務 | `T-數字`；stage：需求／設計／開發／Refactor／測試／驗證；status：backlog／todo／doing／review／done |
| `task_deps` | 任務前置 | 不可自己依賴自己；延後會沿這張表連動 |
| `design_advice` | 設計建議 | `approved=1` 代表已採用 |
| `specs` | 規格檔 | version、hash 由 `spec.sync` 更新 |
| `features`、`feature_edges` | 需求 DAG | 不可有循環；id 形如 `F1`、`F1-3`、`F1-2-1` |
| `dag_commits` | 線性歷史 | 唯一索引保證只有一條線；tag 唯一；還原＝新 commit |
| `sdd_*` | SDD session、問答、決策、提案 | 一個需求同時只有一個 active session |
| `arch_*`、`infra_*` | 架構圖、評估、infra reference、待套用更新 | 評估有 `stale` 旗標 |
| `dream_*`、`notes`、`wiki_pages`、`review_items`、`domain_knowledge` | Dreaming 流程 | review 有 conflict 時 approve 必須指定 resolution |
| `events` | 每筆實際變更的紀錄 | 只有真的改了才寫 |
| `applied_batches` | 已套用的 batch_id | 重貼同一批次會回報 already_applied |

完整 SQL：`../assets/schema.sql`。
