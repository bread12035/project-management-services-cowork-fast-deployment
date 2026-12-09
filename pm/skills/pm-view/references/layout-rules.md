# 畫面版面規則（對應 PM-PoC-UI-Spec v2／Requirements v2.3）

## 主題
- 本期只實作 `ivory`（暖紙）。`pm/config.json` 的 `theme` 設成別的值時，`common.theme()` 會警告並退回 `ivory`。
- 顏色只用 `style.css` 的 `:root` token；固定色票（chip、狀態、圖的類別色）集中在檔尾 `PALETTE-CLASSES` 區塊。元件不要寫色碼。
- 不用外部字型、`@import`、`<link>`；標題用 serif 系統字堆疊。

## 外殼
- 上方 header：左欄開關、「Coding Factory: Project <專案名>, spec」、`範例資料` chip、`本機 SQLite · <db>`、`rev N · 時間 · 唯讀快照`、指令籃（有數量徽章）、專注模式、右欄開關。
- 左欄：導覽（九頁）＋該頁「檢視設定」。寬 240px，收合成 56px 的 rail（只剩圖示）。
- 中欄：最小寬 560px，頁面標題＋說明＋主要操作。
- 右欄：寬 320px，收起時**內容從 DOM 移除**。選取任務、Feature、方塊時自動展開。
- 專注模式＝左欄 rail ＋ 右欄收起；再按一次還原。
- 視窗 <1100px：右欄預設收起（只在第一次載入決定）；<800px：三欄改為上下堆疊；0.2 秒動畫在 `prefers-reduced-motion` 下關閉；可按控制項至少 44px 高。

## 檢視設定（prefs）
- 四種控制項：下拉選單、兩顆一組的切換鈕、開關列、核取方塊列。
- 存在 `localStorage` 的 `pm:<project>:prefs`；不可用時退回記憶體並在 header 顯示「本次不保存」。
- 不寫 db、不產生 op、`rev` 不變。左欄 Dreaming 的排程開關例外：它改的是資料（`dream.job`），所以走指令籃。

## 操作
- 右欄主按鈕只把 op（附 `expect`）放進指令籃，先顯示「放進指令籃的內容」預覽。
- 已在籃子裡的項目用「待送出」標記，不覆蓋原本的值。
- 沒有對應 op 的動作（匯出 PNG、存成設計文件…）只顯示提示「要由 Claude 執行」。

## 圖
- DAG／架構圖用絕對定位的 div 當節點，每一段連線一個小 `<svg>`（水平段、垂直段分開，各自有唯一的 marker），箭頭停在節點外緣。
- DAG 座標來自資料的 `features[].layout`（左上角 x,y）；畫布寬＝最大 x＋200＋32。

## Coding Factory 進度圖與步驟方塊
- 進度圖（`.fstep`）在**每一頁**中欄最上方：8 個節點（✓＝完成、實心橘＝進行中並跳動、琥珀＝需重做、空心＝尚未完成），已完成的節點之間連線變綠；Requirement Clarification 頁會黏在上方。`prefers-reduced-motion` 下不跳動。
- Requirement Clarification 頁 = 8 個方塊（`.fbox`），一個步驟一個；尚未開始的方塊是虛線外框、顯示「尚未完成」，每個方塊都有「技能設定」。
- 打開頁面時自動捲到目前這一步。方塊與進度圖都只用 `:root` token。
