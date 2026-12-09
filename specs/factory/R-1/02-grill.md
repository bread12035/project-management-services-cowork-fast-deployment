# Grill-me：優化 Coding Factory（R-1）

## Q1　v3 分支和目前的 Coding Factory 分支都從 main 分出去，兩邊都大改了 app.js、style.css、ops.py、schema、tests。v3 是「全英文、移除 Dreaming、Feature Map 取代需求 DAG、新增 Request & Design 頁（來源→grill→spec→review→提案變 feature）」；我們是「Requirement Clarification 8 步驟 + cf_* 資料表 + 每頁進度圖」。兩者的 Request & Design 與 Requirement Clarification 功能高度重疊。整合時重疊的部分要怎麼取捨？

選項：A. 以 Coding Factory 為主：Requirement Clarification 取代 Request & Design 頁／只合入 v3 其餘部分（Feature Map、拖曳看板、移除 Dreaming、英文化）|B. 以 v3 為主：保留 Request & Design／8 步驟改接在它上面|C. 兩頁並存：Request & Design 當輕量入口／Requirement Clarification 當完整流程|D. 其他（請說明）

- 建議：A。Coding Factory 的 8 步驟已涵蓋 v3 Request & Design 的全部功能（來源輸入、grill、spec、review），還多了驗收標準與 approve 關卡；v3 獨有、值得合入的是 Feature Map 樹狀/建置順序、拖曳看板、移除 Dreaming 與英文化。
- 答：A。以 Coding Factory 為主：Requirement Clarification 取代 Request & Design 頁，只合入 v3 其餘部分（Feature Map、拖曳看板、移除 Dreaming、英文化）。

## Q2　Code 頁面的「repo」要怎麼輸入與保存？（你說沒有輸入就反問）

選項：A. 專案層級預設 repo 存進 .db／每次開發某個 feature 時可覆寫；兩邊都沒有就在聊天室反問／使用者回答後寫回 .db|B. 只存在每個 feature 的開發紀錄（每次都要輸入）|C. 只放在 pm/config.json／不進 .db|D. 其他（請說明）

- 建議：A。多數 feature 都在同一個 repo，預設值免得每次重打；覆寫則涵蓋少數跨 repo 的 feature。repo 寫進 .db，才能讓畫面、指令籃、聊天室三條路徑共用同一份真相，也符合「所有寫入只走 ops」。
- 答：A。專案層級預設 repo 存進 .db，開發某個 feature 時可覆寫；兩邊都沒有就在聊天室反問，使用者回答後寫回 .db。

## Q3　ryan-coding-skills 有五階段：需求（grill、plan.md、feature_list）→ 系統設計 → 開發 → 測試 → 驗證（docs/verification.md、security-review）。前兩階段與我們的 Step 2–7 重複，沿用即可。Code 頁面要負責後面哪幾個階段？（Code Review 頁面另外用 code-sanity-security-check 對照 Feature Map 做 review）

選項：A. Code 頁面 = 開發＋測試（階段 3–4）；驗證（階段 5）交給 Code Review 頁面|B. Code 頁面只做開發（階段 3）；測試與驗證都交給 Code Review 頁面|C. Code 頁面做完整後三階段（開發＋測試＋驗證）／Code Review 頁面是獨立的事後審查|D. 其他（請說明）

- 建議：A。開發與測試是同一個 agent 在同一個 repo 連著做的工作；驗證（含 security-review）本質上是「對照 Feature Map 與驗收標準檢查成果」，正好和 Code Review 頁面（code-sanity-security-check）是同一件事，不必做兩次。
- 答：B。Code 頁面只做開發（ryan-coding-skills 階段 3）。另外：Code Review 頁面的定位是「與工程師一起 code review」，目的是讓工程師熟悉 codebase；頁面名稱改為 Code Review with Eng.

## Q4　Code 頁面只做開發後，ryan-coding-skills 的測試（階段 4）與驗證（階段 5，含 code-sanity-security-check 的測試、Semgrep、security review）要放在哪裡？Code Review with Eng. 的目的已改成「讓工程師熟悉 codebase」，不再是檢查品質。

選項：A. 放進 Code Review with Eng. 頁面：每個 feature 先顯示 agent 跑出的測試／覆蓋率／security 報告（對照 Feature Map 與驗收標準）／再接著帶工程師導讀 codebase|B. 在 Code 頁面開發完成後多一個「驗證」按鈕（仍在 Code 頁面／只是不屬於開發階段）|C. 這一輪不做／測試與驗證維持在聊天室手動叫 skill／之後再排|D. 其他（請說明）

- 建議：A。工程師要熟悉 codebase，先看到「這個 feature 驗證過什麼、結果如何」是最好的導讀起點，且仍然保持三個頁面（Code／Code Review with Eng.／Skills Diagnosis），不必新增頁面或擴大 Code 頁面範圍。
- 答：D。測試與驗證也和開發一起在 Code 頁面完成（ryan-coding-skills 階段 3–5 都在 Code 頁面做完，含 code-sanity-security-check 的測試／Semgrep／security review 與 docs/verification.md）。這取代 Q3 的「Code 頁面只做開發」；Code Review with Eng. 只負責帶工程師熟悉 codebase，不再做測試或驗證。

## Q5　Code Review with Eng. 頁面（目的：讓工程師熟悉 codebase）要產出什麼、怎麼互動？輸入是 repo＋Feature Map（可選一個 feature 或整個專案）。

選項：A. 導讀手冊：agent 依 Feature Map 為每個 feature 產出 walkthrough（建議閱讀順序、對應檔案與關鍵函式、資料流、對應的驗收標準與測試、已知取捨）／頁面顯示並存成文件；工程師的提問與備註記錄在 .db|B. 互動問答：agent 一題一題考／問工程師（像 grill-me）／工程師答錯或不懂的地方轉成待補說明／並存進 .db|C. A＋B：先出導讀手冊／再用問答確認工程師理解／未理解的項目回寫到手冊|D. 其他（請說明）

- 建議：C。導讀手冊解決「從哪裡看起」，問答解決「真的看懂了嗎」；兩者都沿用既有機制（文件放 specs、問答沿用 cf_qa 的一題一答），開發成本低，也最貼近「讓工程師熟悉 codebase」的目的。
- 答：A。導讀手冊：agent 依 Feature Map 為每個 feature 產出 walkthrough（建議閱讀順序、對應檔案與關鍵函式、資料流、對應的驗收標準與測試、已知取捨），頁面顯示並存成文件；工程師的提問與備註記錄在 .db。不做互動問答。

## Q6　Skills Diagnosis 頁面：把 skill 貼上去後，產出「目的、大致執行步驟、修改建議」。這一頁的資料範圍與建議的處理方式要怎麼設計？

選項：A. 獨立頁、不綁需求：每次貼上產生一筆診斷（目的、步驟、建議／存進 .db）；每條建議可採納／駁回（沿用 Step 5 review 的流程）；採納後 agent 產出「修改版 skill」草稿存成檔案／不直接覆蓋原 skill|B. 同 A／但建議只供閱讀／沒有採納／駁回流程|C. 診斷綁在某個需求（R-id）或 feature 底下／隨需求一起管理|D. 其他（請說明）

- 建議：A。skill 是跨專案共用的資產，不該綁在單一需求；沿用 review 的採納／駁回流程可以直接重用既有機制與畫面元件；只出草稿不覆蓋原檔，避免誤改正在使用的 skill。
- 答：B。獨立頁、不綁需求；每次貼上產生一筆診斷（目的、步驟、建議，存進 .db）；建議只供閱讀，沒有採納／駁回流程。

## Q7　Code 頁面「選 feature 進行開發」：要選的單位是什麼，開發完成後要回寫什麼？（前提：Step 1–8 都完成、已有 Feature Map 與 job card／timeline 才能進入）

選項：A. 選一個 feature：頁面列出 feature（含依賴是否已完成、它的 job cards、對應的驗收標準）／開發完成後把該 feature 的 job cards 標為完成／進度（看板、時程、Feature Map 完成度）自動更新；一次一個 feature|B. 選一張 job card（更細的單位）／完成後只更新該張卡與其 feature 的完成度|C. 可一次選多個 feature 批次開發（照 Feature Map 建置順序）／逐個完成並回寫|D. 其他（請說明）

- 建議：A。feature 是驗收標準與 Feature Map 的單位，開發＋測試＋驗證（階段 3–5）以 feature 為單位才有意義；一次一個也符合 ryan-coding-skills「單一 agent」的做法，且依賴未完成的 feature 可以直接擋下，避免亂序。
- 答：A。選一個 feature：頁面列出 feature（依賴是否完成、job cards、對應驗收標準），開發完成後把該 feature 的 job cards 標為完成，看板／時程／Feature Map 進度自動更新；一次一個 feature，依賴未完成的擋下。

## Q8　你在 Q1 選 A，包含合入 v3 的「全英文」。v3 把 UI、skills、references、scripts、範例資料、測試全改成英文；我們的 Coding Factory（Requirement Clarification、8 步驟、進度圖、pm-factory skill、step-protocol、測試）目前是中文。英文化的範圍要多大？

選項：A. 全部英文（跟 v3 一致）：程式碼、畫面、skills、文件、測試都改英文；你輸入的資料（需求、問答、spec 內容）維持原語言／聊天室溝通仍用中文|B. 只有畫面（UI 字串、header、頁名）英文／skills／文件／測試維持中文|C. 不英文化：保留中文／不合入 v3 的英文化部分|D. 其他（請說明）

- 建議：A。v3 已經把其他部分全英文化，只有 Coding Factory 這部分是中文的話，合併後會中英混雜、日後維護成本更高；使用者資料不翻譯，所以不影響你實際輸入與閱讀自己的內容。新增的 Code／Code Review with Eng.／Skills Diagnosis 三頁也直接用英文寫。
- 答：A。全部英文（跟 v3 一致）：程式碼、畫面、skills、文件、測試都改英文；使用者輸入的資料維持原語言，聊天室溝通仍用中文；新增三頁直接用英文寫。

## Q9　資料模型要怎麼合？我們的 Step 7 目前寫入「需求 DAG」（features + feature_edges + dag_commits）；v3 把 DAG 換成 Feature Map（features 樹狀 + feature_deps 建置順序 + 完成度 roll-up），並新增 requests／request_*／doc_reviews／review_findings 等 Request & Design 資料表，同時移除 Dreaming 的表。Q1 選 A 之後，這些怎麼處理？

選項：A. 採用 v3 的 Feature Map 資料模型（樹狀 + feature_deps）；Step 7 的 factory.map.set 改寫入它；移除 DAG（feature_edges／dag_commits）、整個 pm-request 與 request_* 相關表、Dreaming；cf_* 表保留並沿用 v3 的 schema 版本升級|B. 同 A／但 request_* 相關表先保留（只是不再顯示頁面）／以免舊資料遺失|C. 兩套 feature 模型並存（DAG 給舊頁、Feature Map 給新頁）|D. 其他（請說明）

- 建議：A。Coding Factory 已經取代 Request & Design，留著沒有人寫入的 request_* 表只會讓 schema 越來越亂；兩套 feature 模型並存會造成兩份真相。舊的範例資料庫 project_A.db 隨 v3 的範例資料重建，本專案的 coding_factory.db 只有 cf_* 與 features 需要遷移，目前 features 是空的，風險很低。
- 答：A。採用 v3 的 Feature Map 資料模型（樹狀 + feature_deps）；Step 7 的 factory.map.set 改寫入它；移除 DAG（feature_edges／dag_commits）、pm-request 與 request_* 相關表、Dreaming；cf_* 表保留。

## Q10　整合的做法與成果放哪裡？兩邊的 app.js／style.css／ops.py／schema／tests 都大改過，直接 git merge 會有大量衝突。

選項：A. 在我們的工作分支 claude/sharp-shannon-ih6vz7 上 git merge origin/v3-request-design-feature-map／逐檔解衝突（保留 v3 的 Feature Map／拖曳看板／英文化／Coding Factory 的 8 步驟疊上去並翻成英文）；合併歷史完整保留；不動 v3 分支與 main／也不開 PR（你要才開）|B. 以 v3 為底重做：從 v3 分支開新分支／把 Coding Factory 的功能手動移植上去（歷史不連續／但衝突較少、結果較乾淨）|C. 只挑 v3 的部分檔案（Feature Map、拖曳看板）cherry-pick／不整個合併|D. 其他（請說明）

- 建議：A。保留兩邊完整歷史，日後追溯誰改了什麼比較容易；衝突雖多但都在已知的幾個檔案，而且我們有 49 個測試可以逐步驗證解衝突有沒有弄壞東西。成果只放在工作分支，不會影響 v3 或 main。
- 答：A。在工作分支 claude/sharp-shannon-ih6vz7 上 git merge origin/v3-request-design-feature-map，逐檔解衝突；不動 v3 分支與 main。整合完成後再開 PR 到 main（使用者已明確要求）。
