# 展開子任務

1. 讀 `specs/openspec/<id>/spec.md`，列出可獨立驗收的步驟（每步 1–5 個工作天）。
2. 每步決定 `stage`（需求／設計／開發／Refactor／測試／驗證）與工作天；順序＝前置關係。
3. 寫成 `expand-draft.json`：`{"spec": "...", "parent_task": "T-107", "note": "...", "steps": [{"title": "...", "stage": "Refactor", "workdays": 2}]}`。
4. 給使用者看；核准後用批次 `task.add`（`parent_id`、`spec_id`、`note: 預估 N 工作天`）寫入，必要時 `dep.add`。
5. 不要自行排日期；日期用 `task.shift`／`task.set` 在核准後調整。
