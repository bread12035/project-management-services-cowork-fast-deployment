# 各步驟的做法與 JSON 格式

## Step 1　需求輸入
使用者貼來的需求原文存成文件（`save --step 1`）。**不要改寫、不要補內容**；看不懂的地方留給 Step 2 問。

## Step 2　Grill-me（載入 grill-me）
- 一次只問一題；每題附你的建議答案與理由（`ask --recommend`），可附選項（`--options a,b`）。
- 使用者回答後立刻 `answer`。使用者說「跳過 Q3」→ `skip`。
- 沒有 open 的問題、且已沒有模糊地帶 → `done`（還有未回答的題目會被擋，除非 `--force`）。

## Step 3　Acceptance Criteria（載入 /set-acceptance-criteria）
- 依需求與 grill 結果，列出**功能面**與**系統面**驗收標準，每條 `ac-add --kind functional|system --text …`；最多 20 條（`pm/config.json` 的 `factory.max_criteria`）。
- 逐條和使用者確認：`ac-set --id AC-3 --status confirmed`；不要的 `--status dropped`；全部同意 `ac-confirm`。
- 全部確認或丟棄後 `done`。同時產生 `feature_list.json`（`id`、`category`、`description`、`status`、`passes:false`）。

## Step 4　Spec（整合）
- 先 `context --step 4`：會列出需求原文、grill 問答、驗收標準。
- spec 要：寫出目標與範圍、已決定事項（來自 grill，不要再改）、每一條 AC 的對應段落（找不到對應的就是漏了）、未決事項放「待釐清」。
- `save --step 4 --file spec.md`；每次存入會升一版（`cf_steps.version`）。

## Step 5　Review（載入 elephant-goldfish-doc-reviewer）
- 審 `04-spec.md`；每個建議 `review-add --body … --severity must|should|nit --skill …`（第 N 輪建議用 `--round new`）。審完沒有發現 → `review-add --clean`。
- 使用者決定：`review-set --id N --status adopted|dismissed`（畫面上是「採納／略過」）。
- 採納的建議由你改進 spec：`save --step 4 --text … --applies N,M`（建議會自動變成「已寫進 spec」），然後跑下一輪，直到沒有待處理的建議。`done`。

## Step 6　Final Spec
- `save --step 6 --from-spec`（把目前的 spec 當最後一版）或貼全文。
- **Approve**（使用者按鈕，或 `approve --gate spec`）：登記成已核准的規格（`specs` 的 `factory-<R-id>`）、Step 6 完成、Step 7 自動開始。

## Step 7　Architecture ＋ Feature Map
先 `context --step 7`。兩個都要有，才能 `approve --gate design`。

`map-set --file map.json`（Feature Map，寫進需求 DAG）：
```json
{"features": [
  {"key": "a", "title": "Job Card 清單", "summary": "…", "ac": ["AC-1"]},
  {"key": "b", "title": "效能", "parents": ["a"], "ac": ["AC-2"]}
]}
```
`key` 只在這份 JSON 內有效；`parents` 可用 key 或既有的 F 編號；`ac` 是驗收標準的 id（會檢查存在，沒被任何 feature 涵蓋的 AC 會警告）。重做用 `--replace`。

`arch-set --file arch.json`（架構圖，寫進系統架構）：
```json
{"diagram": {"title": "…", "skill": "diagram-design", "path": "arch/diagrams/x.html"},
 "nodes": [{"id": 1, "name": "Cowork", "kind": "self", "col": 0, "descr": "…"}],
 "edges": [{"src": 1, "dst": 2, "label": "ops", "style": "solid"}],
 "assess": [{"feature": "a", "verdict": "ok", "rationale": "…", "nodes": ["1"]}]}
```
`kind`：self／infra／external；`col`、`y` 決定位置（`y` 省略時自動排）；`verdict`：ok／ok_optimize／adjust／gap。

**Approve**（`approve --gate design`）：Step 7 完成、Step 8 自動開始。

## Step 8　Job Card ＋ Timeline
`jobs-set --file jobs.json [--start 2026-12-10] [--replace]`：
```json
{"cards": [
  {"key": "j1", "title": "建立 schema", "stage": "開發", "skill": "ryan-coding-skills", "workdays": 2, "features": ["a"], "ac": ["AC-1"]},
  {"key": "j2", "title": "效能優化", "stage": "開發", "workdays": 3, "after": ["j1"], "features": ["b"], "ac": ["AC-2"]}
]}
```
- `stage`：需求／設計／開發／Refactor／測試／驗證；`after` 的 card 要排在前面。
- 不給日期時，依 `workdays` 與 `after` 自動排時程（只算工作日、扣掉 `holidays`）；也可以給 `start_date`／`end_date`。
- 每條 AC 至少要落在一張 card；測試、驗證類的 card 放在開發之後。完成後 `done`，需求狀態變成 `done`。
