---
name: pm-view
description: 重建專案管理畫面（看板、時程、DAG 等九頁）並更新 artifact。說「更新畫面」時使用。
---

# pm-view：畫面

畫面是 **唯讀快照**：九頁（總覽、時程、需求 DAG、SDD 訪談、規格與任務、架構、Dreaming、交接、報告）。要改東西，在畫面上操作會先放進**指令籃**，使用者複製 JSON 貼回 Cowork，由 pm-crud 套用。

## 流程
1. `python pm/skills/pm-view/scripts/build_view.py` → `dist/view.html`（單一檔案，資料內嵌在 `<script id="pm-data">`）。
2. 若有 artifact 功能，把 `dist/view.html` 發佈成 artifact（更新同一個，不要新開）。沒有就把檔案交給使用者用瀏覽器開。
3. 回報 `rev` 與產生時間；提醒畫面是 rev N 的快照。

## 何時要重建
- 任何 apply-batch 之後使用者要看結果。
- SDD 每回答 `sdd_refresh_every`（預設 3）題，批次結果的 `agent_todo` 會要求重建。
- 使用者說「更新畫面」。

## 規則
- 畫面只讀 `viewdata.build_data()` 的結果（唯讀），不另外查庫、不寫庫。
- 路由用 `#main`、`#dag`…（artifact 環境只允許單純的 `#名稱`）。
- 不用 `alert`／`prompt`；複製只在點擊事件裡呼叫 clipboard，失敗時顯示可全選的文字框。
- 指令籃的合併、衝突、已套用偵測見 `pm-basket`；pm-data 欄位見 `references/view-data-contract.md`。
