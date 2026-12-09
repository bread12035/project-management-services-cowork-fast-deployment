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

## Coding Factory（schema v3）
| 表 | 內容 |
|---|---|
| `cf_requirements` | 需求 `R-n`、標題、狀態（active／done／archived） |
| `cf_steps` | 每個需求 8 列：`step` 1–8、`status`（todo＝尚未完成／doing／done／stale＝需重做）、`skills`（JSON）、`path`／`hash`／`version`（步驟文件）、開始與完成時間 |
| `cf_qa` | Step 2 的 grill 問答（`status` open／answered／skipped，`recommend` 是 Claude 的建議） |
| `cf_criteria` | Step 3 的驗收標準 `AC-n`（`kind` functional／system，`status` proposed／confirmed／dropped；每個需求最多 20 條） |
| `cf_reviews` | Step 5 的建議（`round`、`severity` must／should／nit、`status` open／adopted／applied／dismissed） |
| `cf_links` | Step 6–8 的產出掛回需求：`kind` feature／diagram／task／spec，`meta` 放 key 與對應的 AC |

步驟順序由 ops 強制：前一步 `done` 才能開始下一步；上游內容改了，後面已完成的步驟變 `stale`。
