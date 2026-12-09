# Acceptance Criteria：優化 Coding Factory（R-1）

## 功能面

- [ ] **AC-1**　Code 頁：列出 Feature Map 的 feature，顯示依賴是否完成、對應 job cards 與驗收標準；Step 1–8 未全部完成時頁面鎖定並顯示原因。（待確認）
- [ ] **AC-2**　Code 頁一次只能選一個 feature；選到依賴尚未完成的 feature 時被擋下，並列出未完成的依賴。（待確認）
- [ ] **AC-3**　repo：專案層級預設 repo 存進 .db，開發某個 feature 時可覆寫；兩邊都沒有時在聊天室反問，使用者回答後寫回 .db。（待確認）
- [ ] **AC-4**　Code 頁用 ryan-coding-skills 階段 3–5（開發、測試、驗證）處理選定的 feature，沿用已有的需求／grill／驗收標準／設計，不重做階段 1–2；每次執行記錄狀態、repo、對應 feature 與驗證文件路徑。（待確認）
- [ ] **AC-5**　驗證結果（測試、覆蓋率、Semgrep、security review 摘要與 docs/verification.md 路徑）存進 .db；驗證未通過時該 feature 不能標為完成。（待確認）
- [ ] **AC-6**　feature 開發＋驗證通過後，其 job cards 標為完成，看板、時程與 Feature Map 完成度自動更新。（待確認）
- [ ] **AC-7**　Code Review with Eng. 頁：輸入 repo 並選一個 feature 或整個專案，agent 依 Feature Map 產出導讀手冊（建議閱讀順序、對應檔案與關鍵函式、資料流、對應驗收標準與測試、已知取捨），存成文件並顯示在頁面。（待確認）
- [ ] **AC-8**　Code Review with Eng. 頁：工程師可對每個 feature 的導讀加提問與備註，存進 .db；此頁不做測試或驗證。（待確認）
- [ ] **AC-9**　頁名在導覽、header、文件與 skill 中一律為「Code Review with Eng.」，不再出現舊名 Code Review。（待確認）
- [ ] **AC-10**　Skills Diagnosis 頁：貼上 skill 全文後產生一筆診斷（目的、大致執行步驟、修改建議）存進 .db，可瀏覽歷史診斷；建議只供閱讀，無採納／駁回流程。（待確認）
- [ ] **AC-11**　Skills Diagnosis 獨立於需求，且不會修改或覆蓋被貼上的原 skill。（待確認）
- [ ] **AC-12**　整合 v3：Requirement Clarification 取代 Request & Design 頁並維持為第一頁；合入 Feature Map 頁與可拖曳看板；移除 Dreaming。（待確認）
- [ ] **AC-13**　Step 7 的 Feature Map 寫入 v3 資料模型（features 樹狀＋feature_deps）；移除 DAG（feature_edges、dag_commits）、pm-request 與 request_* 表。（待確認）
- [ ] **AC-14**　既有 8 步驟流程（順序限制、stale、Approve 關卡、聊天室捷徑）在整合後行為不變；Step1–Step8 進度圖出現在包含三個新頁在內的每一頁上方。（待確認）
- [ ] **AC-15**　三個新頁都沿用兩條改法：畫面→指令籃→貼到聊天室，或直接在聊天室說，兩者都寫 .db。（待確認）

## 系統面

- [ ] **AC-16**　所有寫入只經 ops.apply_batch（冪等 batch_id、整批原子、衝突 skip/warn/abort）；新增的 op 都登記在 ops 表，不得直接寫 SQL。（待確認）
- [ ] **AC-17**　全部英文化：程式碼、畫面、skills、文件、測試；使用者輸入的資料保持原語言。（待確認）
- [ ] **AC-18**　畫面維持單檔唯讀 HTML，顏色只用主題 token、不引用外部資源；空資料庫與範例資料下每一頁都無 JS 錯誤。（待確認）
- [ ] **AC-19**　整合後既有與新增測試全部通過；coding_factory.db 遷移到新 schema 後 R-1 的 Step 1–2 資料（需求、10 題問答）完整保留。（待確認）
- [ ] **AC-20**　成果以 merge 方式放在 claude/sharp-shannon-ih6vz7（保留兩邊歷史），不動 v3 分支與 main；測試通過後再開 PR 到 main。（待確認）
