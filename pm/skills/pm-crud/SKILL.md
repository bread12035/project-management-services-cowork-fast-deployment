---
name: pm-crud
description: 新增、修改、延後、刪除任務，並套用 pm-changes JSON 或「T-106 → 進行中」這類指令。貼上 JSON 變更、或要改任務時使用。
---

# pm-crud：任務與批次

## 流程
1. 使用者貼來 `pm-changes/1` JSON（通常來自畫面指令籃）或短指令（「T-105 延後 3 天」）。
2. 短指令先 `crud.py parse "…"` 轉成 ops；看過沒問題再 apply。
3. 先 `--dry-run`（會顯示會改什麼但不寫入），再正式 `apply-batch`。
4. 回報：實際改了什麼、**被跳過的衝突**、`agent_todo`（R 類操作要你接著做的事）。

> 通則：**所有寫入都走 `ops.apply_batch`**（腳本只是單一 op 的包裝）。不要直接對 `project_A.db` 下 INSERT／UPDATE／DELETE。

## 指令
```
python pm/skills/pm-crud/scripts/crud.py apply-batch [--file F | stdin] [--dry-run] [--on-conflict skip|warn|abort] [--actor NAME]
python pm/skills/pm-crud/scripts/crud.py parse "T-105 延後 3 天"
python pm/skills/pm-crud/scripts/crud.py list [--status doing] [--stage 開發] [--json]
python pm/skills/pm-crud/scripts/crud.py show T-106
python pm/skills/pm-crud/scripts/crud.py task add|set|shift|remove ...    dep add|remove TASK AFTER
python pm/skills/pm-crud/scripts/crud.py export-items --to code --task T-105 --kinds spec,dag,tasks,decisions --out FILE
```
退出碼：0 成功、1 驗證失敗（整批不寫入）、2 系統錯誤。

## 規則
- **整批原子**：任何一個 op 驗證失敗，整批不寫入，錯誤會指出是第幾個操作。
- **冪等**：同一個 `batch_id` 再貼一次 → `already_applied`，不會重複改。
- **衝突**：`task.set` 可帶 `expect`（畫面上看到的舊值）。資料庫目前值不同時，預設 `skip`（跳過該項並回報），也可 `warn`（仍套用並警告）或 `abort`（整批中止）。
- **延後連動**：`task.shift` 預設連動後續任務（沿前置關係順延），結果的 `cascaded` 會列出。
- **刪除**要 `confirm: true`；文字捷徑「刪除 T-x」只會解析成需要確認，要先問使用者。
- **R 類操作**（`spec.expand`、`view.refresh`、`report.refresh`、`handoff.commit`、`dream.run`、`arch.reassess`、`arch.redraw`）資料庫不變，結果的 `agent_todo` 是要 agent 接著做的工作。

詳見 `references/ops-reference.md`（每個 op 的欄位）與 `references/command-grammar.md`（文字捷徑語法）。
