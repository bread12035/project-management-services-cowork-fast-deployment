---
name: pm-spec
description: 管理需求與規格檔（plan.md、OpenSpec）、同步版本與 hash、展開 refactor 子任務。說「展開 refactor」「同步規格」時使用。
---

# pm-spec：規格

規格檔在 `specs/`（`plan.md` 由 SDD 產生；OpenSpec 在 `specs/openspec/<id>/spec.md`）。資料庫記錄每份規格的版本與 hash。

## 流程
- **同步**：說「同步規格」→ `python pm/skills/pm-spec/scripts/spec.py sync`（或批次 `spec.sync`）。內容有變 → version +1、hash 更新；有任務綁這份規格就提醒狀態。
- **展開 refactor 子任務**：說「展開 refactor-xxx」→ 放 `spec.expand` 操作 → 你讀規格，產出子任務草案（`expand-draft.json`：steps[title, stage, workdays]）給使用者看，**核准後**才用 `task.add`（`parent_id`、`spec_id`）寫入。畫面「規格與任務」頁可一鍵把草案放進指令籃。
- **採用設計建議**：`advice.adopt`（把建議標為已採用；要不要據此改規格或任務，另外用 `task.set`／SDD 處理）。

## 規則
- `plan.md` 是**衍生物**，手改會被 `meta.plan_hash` 偵測；要改請走 SDD。
- hash 一律呼叫 `pm-handoff/scripts/hash.py`（NFC、LF、去行尾空白、SHA-256 前 8 碼），不要另寫第二份演算法。
- 規格超過 50KB 建議拆檔（交接時會警告）。

細節見 `references/expand-protocol.md`。
