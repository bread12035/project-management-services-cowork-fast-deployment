# Review：優化 Coding Factory（R-1）

## 第 1 輪（審 spec v1）

- #1 [必改] F1「feature 完成」的定義自相矛盾：AC-6 寫「feature 狀態更新」，§8-2 預設「不擴充 feature 狀態」，依賴完成與 AC-2 擋下條件無法實作。建議：寫成決定——feature 完成＝其所有 job cards 為 done（派生值）；complete 在同一個 batch 內呼叫既有 task.set，不另寫狀態轉換。（Zoom Out／Design Critic／Comprehension）　— 待處理
- #2 [必改] F2 沒有現況、問題陳述與詞彙；AC 與 Q 只有編號：Step1–8、R-1、Feature Map、job cards、指令籃、agent_todo、v3、DAG、Dreaming 都沒定義，§7 沒有 AC 內容，§2 沒有 Q 題意。建議：加「背景與問題」、Step1–8 表、詞彙表；§7 加 AC 一行摘要；§2 加題意與理由。（Comprehension／Structural／Design Critic／Zoom Out／Style）　— 待處理
- #3 [必改] F3 缺 Alternatives Considered：merge vs rebase／cherry-pick、採用 v3 模型 vs 兩模型並存、Code 頁內建流程 vs 只產 handoff 封包、repo 存 .db vs pm/config.json，都沒寫被拒絕的理由。建議：新增章節，每個決定 2–3 個選項與具體拒絕理由。（Structural／Design Critic）　— 待處理
- #4 [必改] F4 缺 Risks & Mitigations：遷移失敗與資料遺失、merge 解錯、對使用者 repo 執行測試與 Semgrep（等於執行任意程式碼）、repo 覆寫沒驗證、貼入的 skill 全文是不受信任輸入、running run 卡死、併發 run。建議：新增獨立章節逐項寫緩解。（Structural／Design Critic）　— 待處理
- #5 [建議] F5 Code 頁執行機制與既有 Cowork↔Code 交接（pm-handoff）的關係沒交代：agent 在哪跑、repo 是路徑／URL／分支、結果如何回到 .db。建議：決定 Code 頁是否為 handoff 的前端；寫出 Start→complete 端到端資料流與每步由誰執行；定義 repo 格式與驗證。（Zoom Out／Design Critic）　— 待處理
- #6 [建議] F6 進入條件循環與多需求泛化：「R-1 的 Step 1–8 done」才開放 Code 頁，但 Code 頁是 R-1 的交付物；Step 8 未定義；寫死 R-1；父層 feature 能否被選沒寫。建議：改為「所選 feature 所屬需求的 Step 1–8 done」；只有葉節點可選；寫出 R-1 自身的 bootstrap（三頁完成前用既有方式開發）。（Comprehension／Design Critic／Catalyst／Zoom Out）　— 待處理
- #7 [建議] F7 code run 狀態機與驗證條件：失敗判準（覆蓋率門檻、Semgrep／security review 等級）沒寫；verify 是自我申報；running 沒有放棄出口；單一 running 只是畫面規則；階段 4–5 依賴 plan.md 但 spec 說不重寫。建議：running→passed｜failed｜abandoned；通過條件可機械判斷（驗證文件存在＋hash、測試無失敗、blocking 發現為 0）；DB 層強制同 feature 只有一個 running；寫出階段 3–5 吃 Final Spec＋AC 的輸入對映。（Zoom Out／Design Critic／Catalyst／Style）　— 待處理
- #8 [建議] F8 資料模型沒對齊既有 pattern：為一個預設 repo 新增 cf_settings（meta 已可存）；診斷的 purpose／steps／suggestions 存 DB，違反「內容以檔案為準」；source_path 與 source.md 重複。建議：預設 repo 放 meta（code.default_repo）；診斷整份寫成 diagnosis.md，DB 只記 id、name、source_hash、path、created_at；複用 _doc／doc_text。（Zoom Out／Comprehension／Style／Design Critic）　— 待處理
- #9 [建議] F9 移除範圍與遷移的波及面沒列：刪除清單（檔案／表／op／skill）、Dreaming 的表、pm-sdd／pm-spec／pm-dag／pm-dream、handoff 的 dag kind、PM_AGENT 意圖表、init_db --migrate 做不到改模型與刪表、test_t41／t42 調整、回滾、request_* 資料處理。建議：列刪除／保留清單與下游處理，寫明遷移機制與回滾（backups/）。（Zoom Out／Design Critic／Comprehension）　— 待處理
- #10 [建議] F10 Code Review with Eng. 的提問與備註沒有消費者：cf_walkthrough_notes 的 question 存了沒人回答，與「不做互動問答」邊界模糊。需你決定：(a) 刪除 cf_walkthrough_notes 與 factory.walkthrough.note，工程師直接編輯手冊檔當備註（Zoom Out 建議）；(b) 保留並明寫「question 只是儲存的文字，agent 不回答」。（Zoom Out／Design Critic／Style／Comprehension）　— 待處理
- #11 [建議] F11 導讀手冊的命名、hash、版本與過期沒定義：<scope> 規則、hash 對象、重新產生是覆蓋或新增、程式變動後手冊沒有過期訊號。建議：命名用 feature id／project；hash 對象為手冊檔；重新產生＝新版本；記錄產生時的 repo commit，頁面顯示「之後有新 commit」，不新增 stale 機制。（Catalyst／Zoom Out／Comprehension／Design Critic）　— 待處理
- #12 [建議] F12 語言規則自相矛盾：全英文 vs PM_AGENT 規則 9（與使用者用繁中溝通）、test_t42（skill description 含繁中觸發語）、聊天室中文捷徑、本 spec 與步驟文件的語言、agent 產出的導讀／診斷語言。建議：程式碼／UI／skills／references／測試／範例資料英文；使用者資料、步驟文件、聊天室維持原語言；捷徑中英並行；修改 PM_AGENT 規則 9 與 test_t42。（Design Critic／Comprehension）　— 待處理
- #13 [建議] F13 Skills Diagnosis 的輸入路徑與強制機制：貼上走指令籃還是聊天室、op 型態（W／R／W+R）、不受信任輸入、AC-11 如何用測試強制、大小上限與去重、「唯讀」的實際約束。建議：定義輸入路徑與 op 型態；加大小上限與 source_hash 去重；AC-11 用「原檔 hash 不變」測試；寫明「沒有更新 op、UI 只顯示」。（Design Critic／Comprehension／Style）　— 待處理
- #14 [建議] F14 op 與聊天室捷徑沒有對照表：7 個 op 的型態、輸入、expect、錯誤；code-*／walkthrough-*／skilldiag-* 子命令與 parse 捷徑清單；與既有捷徑是否衝突。建議：加 op ↔ 子命令 ↔ 聊天室語句對照表。（Comprehension／Design Critic／Structural）　— 待處理
- #15 [建議] F15 沒有成功指標與分階段順序：Goals 沒有衡量方式；v3 整合與遷移可能是最大工作量。建議：Goals 掛回 §7 驗收標準；加分階段順序（先整合＋遷移，再做三頁）。（Design Critic／Structural）　— 待處理
- #16 [建議] F16 §8 待釐清有阻擋項且未標明預設已採用：§8-2 阻擋 AC-6、§8-3 決定狀態機、§8-4 是 YAGNI 預設、§8-1 的 project_A.db 在別處未出現。建議：2、3、4 轉為本文決定；§8 只留真正未決的項目，標明預設視為已採用。（Zoom Out／Comprehension／Design Critic）　— 待處理
- #17 [小事] F17 措辭與形式小問題：§4.4 把未執行的 merge 衝突清單寫成事實並含指令與分支名（屬實作計畫）；「49 個測試」會過期；「Step1–Step8」寫法不一；「Step」與「階段」並用未區分；§3「其餘沿用 v3 的頁面」籠統；「絕不」加粗；AC 標記不一致；§8-1 標題與內容不符。建議：改為規則性描述並移到實作計畫，統一寫法。（Style／Structural／Zoom Out／Design Critic）　— 待處理
