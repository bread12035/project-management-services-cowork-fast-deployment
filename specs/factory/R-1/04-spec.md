# Spec：優化 Coding Factory（R-1）

## 1. 目標與範圍
用 Coding Factory 開發 Coding Factory 本身。這一輪交付四件事：

1. **Code 頁**：從 Feature Map 選一個 feature，用 ryan-coding-skills 階段 3–5（開發、測試、驗證）完成它。
2. **Code Review with Eng. 頁**：對照 Feature Map 為工程師產出 codebase 導讀手冊，目的是讓工程師熟悉 codebase。
3. **Skills Diagnosis 頁**：貼上 skill，得到目的、大致執行步驟、修改建議。
4. **整合 `v3-request-design-feature-map`**：以 Coding Factory 為主，合入 v3 的 Feature Map、拖曳看板、移除 Dreaming、全英文。

不在範圍：互動問答式的工程師導讀、Skills Diagnosis 的採納／駁回流程、自動改寫原 skill、跨 repo 的批次開發、合併 v3 分支以外的其他分支。

## 2. 已決定事項（來自 Step 2，不再更動）
| 題 | 決定 |
|---|---|
| Q1 | 以 Coding Factory 為主；Requirement Clarification 取代 Request & Design；合入 Feature Map、拖曳看板、移除 Dreaming、英文化 |
| Q2 | 專案預設 repo 存 `.db`，開發 feature 時可覆寫；都沒有就在聊天室反問 |
| Q3＋Q4 | Code 頁做開發＋測試＋驗證（階段 3–5）；**Q4 取代 Q3 的「只做開發」**；Code Review with Eng. 不做測試或驗證 |
| Q5 | Code Review with Eng. 只產導讀手冊 |
| Q6 | Skills Diagnosis 獨立、建議只供閱讀 |
| Q7 | 一次選一個 feature，依賴未完成的擋下，完成後回寫 job cards 與進度 |
| Q8 | 全英文；使用者資料維持原語言 |
| Q9 | 採用 v3 Feature Map 模型；移除 DAG、pm-request、request_*、Dreaming；保留 cf_* |
| Q10 | 在工作分支 merge v3，逐檔解衝突；之後開 PR 到 main |

## 3. 頁面與導覽
導覽順序：Requirement Clarification（第一頁）→ Feature Map → Board → Timeline → **Code** → **Code Review with Eng.** → **Skills Diagnosis** → Architecture → Report → Handoff（其餘沿用 v3 的頁面）。每一頁上方都有 Step1–Step8 進度圖（AC-14）。所有頁名與 skill 中只使用「Code Review with Eng.」（AC-9）。

## 4. 功能規格

### 4.1 Code 頁（AC-1～AC-6）
- **進入條件（AC-1）**：R-1 的 Step 1–8 都是 `done` 才開放；否則整頁鎖定，顯示「哪一步還沒完成」。
- **清單（AC-1）**：列出 Feature Map 的 feature，每列顯示：狀態、依賴（完成／未完成）、job cards、對應驗收標準。
- **選取（AC-2）**：一次只能選一個 feature。若它的 `feature_deps` 中有未完成的 feature，擋下並列出這些依賴。
- **repo（AC-3）**：`.db` 存專案預設 repo（`cf_settings`: `code.default_repo`），每次 code run 可帶 `repo` 覆寫；兩者皆空時，op 回傳 `agent_todo`「請向使用者詢問 repo」，使用者在聊天室回答後由 `factory.code.repo.set` 寫回。
- **執行（AC-4）**：選定 feature 後按 Start，建立一筆 `cf_code_runs`（`feature_id`、`repo`、`status` running/passed/failed、`started_at`、`verification_path`）。agent 載入 `ryan-coding-skills`，只做階段 3–5；階段 1–2 直接沿用 Step 1–7 的產出（需求、grill、驗收標準、Final Spec、Architecture），不重問、不重寫 plan.md／feature_list.json。
- **驗證結果（AC-5）**：`factory.code.verify` 寫入測試通過／失敗數、覆蓋率、Semgrep 摘要、security review 摘要、`docs/verification.md` 路徑。任何一項失敗，run 的狀態是 `failed`，`factory.code.complete` 會拒絕。
- **完成回寫（AC-6）**：`factory.code.complete`（run 為 passed）→ 該 feature 的所有 job cards 設為 `done`、feature 狀態更新，Board、Timeline、Feature Map roll-up 由既有 view-data 自動重算。

### 4.2 Code Review with Eng. 頁（AC-7～AC-9）
- 輸入：repo（沿用 4.1 的預設／覆寫規則）＋範圍（一個 feature，或整個專案）。
- agent 依 Feature Map 產出導讀手冊 `specs/walkthroughs/<scope>.md`：建議閱讀順序、對應檔案與關鍵函式、資料流、對應的驗收標準與測試、已知取捨。`.db` 的 `cf_walkthroughs` 記路徑、hash、版本、scope、repo。
- 工程師可對每個 feature 加提問與備註（`cf_walkthrough_notes`：`walkthrough_id`、`feature_id`、`kind` question/note、`body`、`created_at`）。
- 此頁不執行測試、Semgrep 或 security review（AC-8）；頁名見第 3 節。

### 4.3 Skills Diagnosis 頁（AC-10、AC-11）
- 貼上 skill 全文 → `factory.skilldiag.add`：存 `cf_skill_diagnoses`（`name`、`source_hash`、`source_path`、`purpose`、`steps`（JSON 陣列）、`suggestions`（JSON 陣列，唯讀）、`created_at`）。原文另存 `specs/skill-diagnoses/<id>/source.md`，**絕不**寫回原 skill 位置（AC-11）。
- 頁面可瀏覽歷史診斷；建議只顯示，沒有採納／駁回按鈕。
- 不綁需求：資料表沒有 `req_id`。

### 4.4 整合 v3（AC-12、AC-13）
- 在 `claude/sharp-shannon-ih6vz7` 上 `git merge origin/v3-request-design-feature-map`；衝突檔（app.js、style.css、shell.html、ops.py、viewdata.py、schema.sql、init_db.py、basket.js、tests、文件）逐檔解。
- 保留 v3：Feature Map 頁（樹狀、建置順序、roll-up）、可拖曳看板（drop 只加 `task.set`＋`expect` 到指令籃）、移除 Dreaming、全英文。
- 移除：`pm-request` skill、`request_*`／`doc_reviews`／`review_findings`、Request & Design 頁、DAG（`feature_edges`、`dag_commits`）。
- 保留：`cf_*` 全部、`pm-factory`、Requirement Clarification（第一頁）。
- `factory.map.set` 改寫入 v3 的 `features`（樹狀）＋`feature_deps`；`cf_links` 仍把 feature 掛回需求。

## 5. 流程相容（AC-14、AC-15）
- 既有規則不變：步驟順序、上游修改 → 下游 `stale`、Step 6／7 只能由使用者 Approve、聊天室捷徑（開始 Step N、Q1 答：…、AC-3 確認…）。
- 三個新頁都有兩條改法：畫面 → 指令籃 → 貼到聊天室；或直接在聊天室說（`factory.py` 新增 `code-*`、`walkthrough-*`、`skilldiag-*` 子命令與 `parse` 捷徑）。兩條都經 ops 寫 `.db`。

## 6. 系統規格（AC-16～AC-20）
- **寫入（AC-16）**：新增的 op——`factory.code.repo.set`、`factory.code.start`、`factory.code.verify`、`factory.code.complete`、`factory.walkthrough.save`、`factory.walkthrough.note`、`factory.skilldiag.add`——全部登記在 ops 表，只經 `ops.apply_batch`；有冪等 `batch_id`、整批原子、`expect` 衝突處理、事件紀錄；`test_t41` 持續檢查沒有直接寫 SQL。
- **英文化（AC-17）**：程式碼、畫面字串、skills、references、文件、測試、範例資料全英文；`cf_*` 內使用者輸入的資料不翻譯。
- **畫面（AC-18）**：維持單檔唯讀 HTML；顏色只在 `:root` 與 PALETTE-CLASSES；不引用外部資源；用空資料庫與範例資料各跑一次，每頁都無 JS 錯誤（Node playwright e2e 擴充到新頁）。
- **遷移與測試（AC-19）**：schema 升版；`coding_factory.db` 以遷移腳本（非重建）升級，驗證 R-1 的 Step 1–3（需求、10 題問答、20 條驗收標準）完整保留；既有 49 個測試中屬於被移除功能者刪除，其餘移植；新功能補測試；全數通過。
- **交付（AC-20）**：merge 結果推到 `claude/sharp-shannon-ih6vz7`，不動 v3 分支與 `main`；測試通過後開 PR 到 `main`。

## 7. 驗收標準對照
| AC | 對應章節 |
|---|---|
| AC-1、AC-2 | 4.1 進入條件／清單／選取 |
| AC-3 | 4.1 repo |
| AC-4 | 4.1 執行 |
| AC-5 | 4.1 驗證結果 |
| AC-6 | 4.1 完成回寫 |
| AC-7、AC-8 | 4.2 |
| AC-9 | 3、4.2 |
| AC-10、AC-11 | 4.3 |
| AC-12、AC-13 | 4.4 |
| AC-14、AC-15 | 3、5 |
| AC-16 | 6 寫入 |
| AC-17 | 6 英文化 |
| AC-18 | 6 畫面 |
| AC-19 | 6 遷移與測試 |
| AC-20 | 4.4、6 交付 |

## 8. 待釐清
1. **舊資料**：v3 的 `project_A.db` 範例資料要不要沿用 v3 版本？（預設：沿用 v3 的範例，本專案的 `coding_factory.db` 另外遷移。）
2. **Feature 狀態字串**：v3 的 feature 狀態集合（draft／…）是否足以表示「開發中／已驗證」？若不足，是否在 4.1 新增 `in_progress`／`verified`？（預設：只用 `cf_code_runs` 記開發狀態，不擴充 feature 狀態。）
3. **Code run 的失敗重跑**：同一個 feature 的 failed run 重新開始時，是新增一筆 run 還是覆蓋？（預設：新增一筆，保留歷史。）
4. **Skills Diagnosis 的 `steps`／`suggestions` 內容**由 agent 產生，沒有品質閘門；是否需要上限（例如建議最多 10 條）？（預設：不設上限。）
5. **PR 內容**：PR 描述是否附上 R-1 的驗收標準對照表？（預設：附。）
