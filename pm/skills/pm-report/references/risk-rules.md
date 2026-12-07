# 風險規則（`pm/lib/reportcore.py`）

| rule | 條件 |
|---|---|
| `overdue` | 結束日已過但還沒完成 |
| `prereq_delay` | 前置任務來不及，使本任務無法按時開始 |
| `due_soon` | 3 天內到期但進度不到一半 |
| `approval_pending` | 任務 `approval=pending`（標題會寫已等幾天；有後續任務在等它時會列出） |
| `no_owner` | 還沒完成的任務沒有負責人 |
| `same_spec` | 兩個以上進行中的任務依同一份規格修改（可能互相衝突） |

`on_track`＝沒有 `overdue`／`prereq_delay` 風險。預計完成日由依賴與工作天算出。
