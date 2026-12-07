# 文字捷徑語法（`crud.py parse`）

一行一個指令；解析不了的會列在 `unparsed`，不會默默忽略。

| 你說 | 解析成 |
|---|---|
| `T-106 → 進行中`（待規劃／待辦／進行中／審查／完成，或 backlog／todo／doing／review／done） | `task.set status` |
| `T-106 完成` | `task.set status=done`（pct 自動 100） |
| `T-106 進度 60` | `task.set pct=60` |
| `T-106 負責 Claude` | `task.set owner` |
| `T-105 延後 3 天`／`提前 2 天` | `task.shift`（工作天，連動） |
| `T-106 時程 12/10-12/18` | `task.set start_date／end_date`（年份取今天） |
| `T-108 前置 T-105` | `dep.add` |
| `T-103 核准` | `task.set approval=approved` |
| `新增任務：標題；階段=開發；負責=Claude；前置=T-105,T-106；開始=12/10；結束=12/18` | `task.add`（階段必填） |
| `刪除 T-109` | `task.remove`，但需要使用者確認 |
