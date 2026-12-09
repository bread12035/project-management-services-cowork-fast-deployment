---
name: pm-view
description: 重建專案管理畫面（看板、時程、DAG 等九頁）並更新 artifact。說「更新畫面」時使用。
---

# pm-view：畫面

> Requirement Clarification 頁（原「需求與設計」）的 8 個步驟方塊與規則見 `pm-factory`；這裡只負責把 `.db` 畫出來。

畫面是 **唯讀快照**：九頁（Requirement Clarification、看板、時程、需求 DAG、SDD Session、系統架構、Dreaming、交接、報告）；**每一頁上方都有 Coding Factory 的進度圖**（Step 1 – Step 8，進行中的節點會跳動，點節點回到 Requirement Clarification 的那一步）。header 是「Coding Factory: Project <專案名>, spec」（`pm/config.json` 的 `factory.header_prefix`／`phase`），外殼是暖紙 Ivory 三欄：左欄（導覽＋該頁檢視設定）、中欄、右欄詳情。要改東西，在畫面上操作會先放進**指令籃**，使用者複製 JSON 貼回 Cowork，由 pm-crud 套用。

## 流程
1. `python pm/skills/pm-view/scripts/build_view.py` → `dist/view.html`（單一檔案，資料內嵌在 `<script id="pm-data">`；資料超過約 1.5MB 會警告，`--split` 另存 `dist/view-data.json` 供檢查）。
2. 若有 artifact 功能，把 `dist/view.html` 發佈成 artifact（更新同一個，不要新開；slug 記在 `pm/config.json` 的 `factory.artifact.slug`，用 `get_artifact` 取最新 version 當 `base_version`，再 `publish_files` 以 `index.html` 發佈）。沒有就把檔案交給使用者用瀏覽器開。
3. 回報 `rev` 與產生時間；提醒畫面是 rev N 的快照。

## 何時要重建
- 任何 apply-batch 之後使用者要看結果。
- SDD 每回答 `sdd_refresh_every`（預設 3）題，批次結果的 `agent_todo` 會要求重建。
- 使用者說「更新畫面」。

## 規則
- 畫面只讀 `viewdata.build_data()` 的結果（唯讀），不另外查庫、不寫庫。
- 路由用 `#main`、`#dag`…（artifact 環境只允許單純的 `#名稱`）。
- 版面與主題規則見 `references/layout-rules.md`（UI Spec v2）；主題與左右欄預設值來自 `pm/config.json` 的 `theme`／`layout`（本期只實作 `ivory`）。
- 「怎麼看」（分組、篩選、收合）只存瀏覽器 prefs（`pm:<project>:prefs`），不寫庫、不產生 op、rev 不變；右欄主按鈕只會把 op（含 `expect`）放進指令籃。
- 不用 `alert`／`prompt`；複製只在點擊事件裡呼叫 clipboard，失敗時顯示可全選的文字框。
- 指令籃的合併、衝突、已套用偵測見 `pm-basket`；pm-data 欄位見 `references/view-data-contract.md`。
