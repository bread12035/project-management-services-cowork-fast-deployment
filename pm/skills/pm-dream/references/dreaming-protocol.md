# Dreaming 協議

## 來源（依序嘗試）
1. 資料庫：`events`、`sdd_items`、`design_advice`、`sdd_questions`（一定可用）。
2. `dreaming/inbox/`：使用者放的逐字稿、會議記錄。
3. 若環境有對話搜尋工具，讀取範圍內的對話。不可用時照常運作，並在 run 的 `note` 記「未讀取對話」。

## D1 抽取
- 只讀上次成功 run 之後的新內容。
- 每則筆記聚焦一件事：一個決策、一個概念、一個坑。`kinds` 用 decision／concept／pitfall／fact。
- 去重：同 hash，或同標題＋同來源，不重複建立。
- 完成後 `run-finish --stats '{"read": N, "notes": M}'`。

## D2 整理
- 按主題把 pending 筆記分組；每組決定寫到哪個 wiki 頁，頁已存在＝update，否則 new。
- update 提案要保留舊內容中仍有效的部分；與舊內容矛盾 → `--conflict`，並在 summary 寫清楚矛盾點。
- 信心：high＝多則筆記一致；mid＝單一來源但明確；low＝推測或來源模糊。

## 排程
`dream_jobs` 是顯示與設定的來源。環境有排程功能時，建立 Cowork 排程任務（提示：「請執行 pm-dream 的 D1／D2 流程」），並把 `external_id` 記回；`dream.job` 改 `enabled`／`cron` 時同步。
