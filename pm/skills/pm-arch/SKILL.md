---
name: pm-arch
description: 管理系統架構圖、需求對應評估與公司 infra reference。說「評估架構」「同步 infra」「重畫架構圖」時使用。
---

# pm-arch：系統架構與 infra

每個需求有一張架構圖（節點＝自建／公司 infra／外部；箭頭＝呼叫，虛線＝非同步或可選），並對照公司 infra reference 評估：符合、可再優化、需調整、有缺口。

## 流程
- **評估**：說「評估架構」→ 讀 `arch/reference/`（`infra-catalog.json`、`patterns.md`、`plan-system-design.md`）與 domain 知識，對每個需求寫 `arch.assess`（`verdict`、`rationale`、`nodes[]`、`infra[]`）。
- **同步 infra**：說「同步 infra」→ `arch.py infra-sync arch/reference/infra-catalog-next.json`：新元件直接加入、版本不同的變成**待套用更新**。使用者看過 `arch.py infra-diff` 再 `infra.apply`（或略過 `infra.dismiss`）。套用後引用該元件的評估會被標 `stale`。
- **重新評估**：只重做 `stale` 的項目（`arch.py stale` 列出）。
- **重畫架構圖**：`arch.redraw` → 你用 `diagram-design` 技能重畫，再用 `arch.node.*`／`arch.edge.*`／`arch.diagram.set` 更新資料庫，圖 version +1。

## 指令
```
python pm/skills/pm-arch/scripts/arch.py show [--diagram D] | stale | infra-diff [--component ID] | nodes-json --diagram D
python pm/skills/pm-arch/scripts/arch.py infra-sync FILE
python pm/skills/pm-arch/scripts/arch.py register-asset FILE --kind skill|reference [--name N] [--note N]
```

## 規則
- 評估只依 reference 與 domain 知識，**不要編造**不在目錄裡的 infra；沒有的就寫「缺口」。
- 同步與套用分兩步，讓使用者先看差異。
- 評估方式與裁量標準見 `references/assessment-protocol.md`。
