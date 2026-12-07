---
name: pm-dag
description: 管理需求 DAG：新增 feature、依賴、commit、版本標記、版本還原、關鍵路徑（歷史是一條線，不做分支與合併）。說「DAG」「拆需求」「還原到 v0.2」時使用。
---

# pm-dag：需求 DAG

需求（feature）是節點，依賴是邊（箭頭由 A 指向 B：B 由 A 延伸，或 B 要等 A 完成）。歷史是**一條線**（commit），不做分支與合併；每個批次改了 DAG 就自動接一個 commit（`dag_autocommit`）。

## 指令
```
python pm/skills/pm-dag/scripts/dag.py show|layout|critical-path|blocked|validate
python pm/skills/pm-dag/scripts/dag.py log|versions|diff A B
python pm/skills/pm-dag/scripts/dag.py commit -m "說明" [--tag v0.4]
python pm/skills/pm-dag/scripts/dag.py tag v0.4 [COMMIT]
python pm/skills/pm-dag/scripts/dag.py restore v0.2
```

## 規則
- 新增依賴前檢查循環（`feature.link` 會拒絕並指出循環路徑）。
- 還原到舊版本＝**新增一個 commit**（內容回到舊版），歷史不會被改寫。
- tag 唯一；tag 代表「版本」（v0.1、v0.2…），統計是與前一版相比。
- 關鍵路徑＝權重（任務工作天）最大的上游→下游路徑；被上游卡住的節點會標「被擋」。
- 版面（層、x、y）由 `dagcore.layout` 計算，不要手動指定。

細節見 `references/dag-rules.md`。
