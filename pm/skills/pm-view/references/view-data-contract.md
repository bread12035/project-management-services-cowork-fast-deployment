# pm-data 欄位（`viewdata.build_data`）

| 鍵 | 內容 |
|---|---|
| `project`、`rev`、`today`、`db_name`、`sample`、`generated_at` | 基本資訊；`rev` 會寫進指令籃的 `base_rev` |
| `applied_batches` | 最近已套用的 batch_id，供指令籃偵測「已套用」 |
| `tasks[]` | 任務（含 `deps[]`、`workdays`） |
| `events[]` | 最近的變更紀錄 |
| `specs[]`、`advice[]`、`expand_draft`、`grill_summary[]` | 規格與設計建議（舊欄位，Requirement Clarification 頁不再使用） |
| `dag` | `features[]`（含 `layout{layer,x,y}`、`up`、`down`、`blocked_by`）、`edges[]`、`commits[]`、`versions[]`、`critical_path{weight,path}`、`head`、`dirty` |
| `sdd` | `sessions[]`、`current{questions,items,proposals,preview,plan_preview…}`、`stages[]` |
| `arch` | `diagrams[]`（nodes、edges、assessments）、`infra[]`、`infra_updates[]`、`assets[]`、`last_sync` |
| `dream` | `jobs[]`、`notes[]`、`reviews[]`、`domain`、`domain_bullets`、`wiki_pages[]`、`pending_reviews` |
| `report` | `kpi`、`stages[]`、`risks[]`、`reminders[]`、`advice[]`、`next[]` |
| `config` | `theme`、`layout{left,right}`、`completion_method`（來自 `pm/config.json`） |
| `dag.snapshots{tag}` | 各版本的 `features[]`／`edges[]`，供「版本」下拉與比較 |
| `report.kpi` | 另含 `completion_average`、`completion_weighted`；`stages[]` 另含 `pct_average`、`pct_weighted`（前端切換算法不用重算） |
| `specs[].changed` | 內容 hash 與上次交接不同 |
| `factory` | `meta`（`header_prefix`、`phase`、`steps[8]`、`skill_catalog[]`、`max_criteria`）、`requirements[]`（每個含 `steps[8]`、`current`、`done_n`、`docs{n}`、`qa[]`、`criteria[]`、`reviews[]`、`features[]`、`diagrams[]`、`jobs[]`、`spec`） |
| `handoff` | `log[]`、`remotes`、`outbox_unacked[]`、`scenarios{task,schedule,dreaming}`、`receivers[]` |

DAG 版面（層、x、y）由 Python 的 `dagcore.layout` 算好，前端只負責畫。
