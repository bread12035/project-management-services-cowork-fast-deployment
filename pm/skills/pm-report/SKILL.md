---
name: pm-report
description: 計算完成率、階段進度、風險與下一步，輸出專案報告與設計建議。說「更新報告」「專案進度」時使用。
---

# pm-report：報告

腳本算**事實**（完成率、階段進度、風險、預計完成日）；**建議**由你（agent）另外寫成 `design_advice`，不要塞進腳本。

## 流程
1. `python pm/skills/pm-report/scripts/report.py`（`--print` 只印 Markdown）→ `dist/report.json`、`dist/report.md`。
2. 讀結果，向使用者說：完成度、預計完成日是否準時、風險（每條一句話＋下一步）。
3. 有值得採用的設計建議，用 `advice.add`（`body`、`source_skill`、`task`／`spec`）寫進資料庫，使用者在「規格與任務」頁決定是否採用。

## 規則
- `report.py` 只讀不寫 db。
- 完成度預設簡單平均（`completion_method: average`），也可設 `weighted`（依工作天加權）。
- 風險規則見 `references/risk-rules.md`；每條風險要有 `rule`、`tasks`、`title`、`detail`。
