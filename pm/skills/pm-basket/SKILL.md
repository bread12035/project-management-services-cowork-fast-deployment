---
name: pm-basket
description: 處理使用者從畫面複製來的變更 JSON：格式、衝突、重複貼上。貼上 pm-changes 或問指令籃時使用。
---

# pm-basket：指令籃

使用者在畫面上做的修改，不會直接寫入；會先放進「指令籃」，產生一份 `pm-changes/1` JSON，使用者複製後貼給你。

## 收到貼上的內容時
1. 取出 JSON（外面有說明文字或程式碼框都可以）。
2. `crud.py apply-batch --dry-run` 先看會改什麼。
3. 沒問題就正式套用，回報：改了什麼、被跳過的衝突、`agent_todo`。
4. 同一個 `batch_id` 再貼一次：回報 `already_applied`，不要重複做。使用者在畫面上看到的籃子，下次重建畫面後會自動清空（偵測到 batch 已套用）。

## 格式
```json
{"format": "pm-changes/1", "batch_id": "B-20261207-175020-od9t", "base_rev": 0,
 "note": "從畫面指令籃產生", "on_conflict": "skip",
 "ops": [{"op": "task.shift", "id": "T-105", "days": 3},
         {"op": "task.set", "id": "T-106", "status": "doing", "expect": {"status": "todo"}}]}
```
- `base_rev` 是畫面快照的版本；資料庫已更新到更高版本時，只有 `expect` 不符的項目會被跳過，其他照常套用。
- `on_conflict`：`skip`（預設）／`warn`／`abort`；命令列 `--on-conflict` 優先。

## 籃子的合併規則（畫面端）
同一任務多次 `task.set` 合併成一個（保留最早看到的舊值當 `expect`）；`task.shift` 天數相加（相加為 0 就移除）；`dep.add`↔`dep.remove`、`feature.link`↔`feature.unlink` 互相抵銷；其他同目標的操作以後者取代。

## 衝突怎麼跟使用者說
列出被跳過的項目：「T-106 的狀態在你開畫面後已經被改成 doing（你看到的是 todo），所以沒套用。要用你的值蓋過去嗎？」要蓋過去就重新產生不帶 `expect` 的 op。

格式細節見 `references/basket-format.md`。
