# Spec：優化 Coding Factory（R-1）

> 版本 v2：已採納 Goldfish 第 1 輪的 17 條建議（F1–F17）。修改處對照見文末〈附錄：review 建議對照〉。

## 0. 背景與問題

### 0.1 現況
- **Coding Factory** 是一套專案管理系統（Python 3 標準函式庫、SQLite、單檔唯讀 HTML 畫面）。一個需求（`R-1`…）依序走 8 個步驟；每個步驟的文件放在 `specs/factory/<R-id>/`，資料庫 `coding_factory.db` 記路徑、hash、版本、狀態。
- **所有寫入只經 `ops.apply_batch`**。寫入有兩條路：畫面 → 指令籃（localStorage）→ 複製 JSON 貼到聊天室；或直接在聊天室說（`factory.py` 子命令與 `parse` 捷徑）。
- 目前有兩條分支：**工作分支** `claude/sharp-shannon-ih6vz7`（Coding Factory：Requirement Clarification、`cf_*` 表、需求 DAG、Dreaming）與 **v3 分支** `v3-request-design-feature-map`（全英文、Feature Map、可拖曳看板、Request & Design 頁、移除 Dreaming）。兩邊都從 `main` 分出，彼此沒有合併過。
- 開發 feature 的程式碼目前沒有地方做：Step 8 之後只有任務卡與時程，沒有「選 feature → 開發 → 測試 → 驗證」的入口，也沒有帶新進工程師熟悉 codebase 的導讀，更沒有檢查 skill 本身品質的地方。

### 0.2 這一輪要解決的問題
1. Step 8 之後缺少開發入口（Code 頁）。
2. 完成的 feature 沒有 codebase 導讀（Code Review with Eng. 頁）。
3. skill 寫得好不好沒有地方檢查（Skills Diagnosis 頁）。
4. 兩條分支各自演進，功能重疊（Request & Design vs Requirement Clarification）且衝突，需要整合成一條。

### 0.3 Coding Factory 的 8 個步驟
| Step | 名稱 | 產出 | 核准 |
|---|---|---|---|
| 1 | 需求輸入 | `01-requirement.md` | — |
| 2 | Grill-me | `02-grill.md`、`cf_qa` | — |
| 3 | Acceptance Criteria | `03-acceptance.md`、`feature_list.json`、`cf_criteria` | 使用者逐條確認 |
| 4 | Spec | `04-spec.md` | — |
| 5 | Review | `05-review.md`、`cf_reviews` | 使用者採納／略過 |
| 6 | Final Spec | `06-final-spec.md`、`specs` 的 `factory-<R-id>` | **Approve** |
| 7 | Architecture ＋ Feature Map | `features`、`feature_deps`、架構圖、`cf_links` | **Approve** |
| 8 | Job Card ＋ Timeline | `tasks`、`task_deps`、`feature_tasks`、`cf_links` | — |

Step 8 完成代表需求、spec、設計、任務與時程都備齊；它不包含寫程式。本 spec 新增的 Code 頁在 Step 8 **之後**使用。

### 0.4 詞彙
| 詞 | 意思 |
|---|---|
| R-1 | 需求編號（requirement id）。本專案第一個需求「優化 Coding Factory」 |
| AC-n | 需求的第 n 條驗收標準（Step 3 產生，共 20 條，見 §11） |
| Q-n | Step 2 grill-me 的第 n 題（共 10 題，見 §2） |
| Feature Map | feature 的樹狀結構（`features.parent_id`）加建置順序（`feature_deps`），可 roll-up 完成度（v3） |
| job card | 任務卡，`tasks` 的一列，經 `feature_tasks` 掛在 feature 底下 |
| 指令籃（basket） | 畫面上暫存修改的地方，內容是 `pm-changes/1` JSON，複製後貼到聊天室套用 |
| op／W／R／W+R | 寫入登記表的操作：W 直接寫入；R 只記錄請求並回傳 `agent_todo`；W+R 兩者皆做 |
| `agent_todo` | op 回傳給 agent 的待辦（「請向使用者問 repo」「請執行階段 3–5」） |
| stale | 上游文件被改後，下游已完成的步驟變成「需重做」 |
| ryan-coding-skills | 五階段 coding 流程：1 需求、2 系統設計、3 開發、4 測試、5 驗證。本 spec 說「階段」專指它；說「Step」專指 Coding Factory 的 8 步驟 |
| DAG | 工作分支的舊需求圖（`feature_edges`、`dag_commits`），本輪移除 |
| Dreaming | 工作分支的筆記／wiki／domain 知識功能，本輪移除 |

## 1. 目標、成功指標與順序

### 1.1 目標
1. **Code 頁**：從 Feature Map 選一個 feature，用 ryan-coding-skills 階段 3–5 完成它。
2. **Code Review with Eng. 頁**：對照 Feature Map 為工程師產出 codebase 導讀手冊，目的是讓工程師熟悉 codebase。
3. **Skills Diagnosis 頁**：貼上 skill，得到目的、大致執行步驟、修改建議。
4. **整合 v3**：以 Coding Factory 為主，合入 v3 的 Feature Map、拖曳看板、移除 Dreaming、全英文。

### 1.2 成功指標
- §11 的 20 條驗收標準全部通過（AC-18、AC-19 以測試自動檢查，其餘以測試加手動走一遍確認）。
- 整合後 `python pm/tests/run_all.py` 全數通過，並新增涵蓋三個新頁與新 op 的測試。
- `coding_factory.db` 升級後 R-1 的 Step 1–6 資料（需求、10 題問答、20 條驗收標準、spec、review）完整保留。

### 1.3 不在範圍
互動問答式的工程師導讀、工程師在頁面內寫提問與備註的專用資料結構、Skills Diagnosis 的採納／駁回流程、自動改寫原 skill、跨 repo 批次開發、合併 v3 以外的分支。

### 1.4 分階段順序（這會成為 Step 8 的 job cards 順序）
1. **整合 v3 ＋ schema 升版 ＋ 英文化**（先讓兩條分支合成一條且測試全綠）。
2. **Code 頁**（含 `cf_code_runs` 與 5 個 op）。
3. **Code Review with Eng. 頁**。
4. **Skills Diagnosis 頁**。
5. 文件、測試補齊、PR。

**bootstrap**：Code 頁完成前，R-1 自己的 feature（包含三個新頁）以 job cards 為單位，在聊天室直接用 ryan-coding-skills 開發，不經 Code 頁。Code 頁完成後，之後的 feature 才走 Code 頁。

## 2. 已決定事項（來自 Step 2，不再更動）
| 題 | 題意 | 決定 | 理由 |
|---|---|---|---|
| Q1 | 整合 v3 時，Request & Design 與 Requirement Clarification 重疊，怎麼取捨 | 以 Coding Factory 為主；Requirement Clarification 取代 Request & Design；合入 Feature Map、拖曳看板、移除 Dreaming、英文化 | 8 步驟已涵蓋 Request & Design 的全部功能，還多驗收標準與 Approve 關卡 |
| Q2 | Code 頁 repo 怎麼輸入與保存 | 專案預設 repo 存 `.db`，開發 feature 時可覆寫；都沒有就在聊天室反問 | 多數 feature 在同一個 repo；寫進 `.db` 讓三條路徑共用同一份資料 |
| Q3＋Q4 | Code 頁負責 ryan-coding-skills 哪些階段 | 階段 3–5（開發＋測試＋驗證）都在 Code 頁；**Q4 取代 Q3 的「只做開發」** | 開發與測試驗證是同一個 agent 在同一個 repo 連著做的事 |
| Q3 | Code Review 頁的定位 | 改名 **Code Review with Eng.**，目的是讓工程師熟悉 codebase，不做測試或驗證 | — |
| Q5 | 導讀頁產出什麼 | 只產導讀手冊，不做互動問答 | 導讀解決「從哪裡看起」，且成本低 |
| Q6 | Skills Diagnosis 範圍與建議處理 | 獨立頁、不綁需求；建議只供閱讀，無採納／駁回 | skill 是跨專案共用資產 |
| Q7 | Code 頁選取單位 | 一次一個 feature；依賴未完成擋下；完成後回寫 job cards 與進度 | feature 是驗收標準與 Feature Map 的單位 |
| Q8 | 英文化範圍 | 全英文（程式碼、畫面、skills、文件、測試）；使用者資料維持原語言；聊天室溝通用中文 | 避免合併後中英混雜 |
| Q9 | 資料模型 | 採用 v3 Feature Map 模型；移除 DAG、pm-request、`request_*`、Dreaming；保留 `cf_*` | 不留沒人寫入的表，不留兩份真相 |
| Q10 | 整合做法 | 在工作分支 merge v3 並逐檔解衝突；不動 v3 與 `main`；整合完成後開 PR 到 `main` | 保留兩邊歷史，有測試驗證 |

## 3. Alternatives Considered
| 決定 | 被考慮的選項 | 為什麼沒選 |
|---|---|---|
| 整合方式（Q10） | **rebase** 工作分支到 v3；**cherry-pick** 部分檔案；以 v3 為底重做 | rebase 會改寫已推送的歷史；cherry-pick 讓兩邊歷史斷開、日後追溯困難；重做要手動移植全部功能。merge 保留歷史，衝突集中在已知檔案且有 49 個既有測試可驗證 |
| 重疊功能（Q1） | 以 v3 為主；兩頁並存 | 以 v3 為主要把 8 步驟、驗收標準、Approve 關卡全部重做；並存會有兩條需求入口與兩份資料 |
| 資料模型（Q9） | 兩個 feature 模型並存；只移植 Feature Map 的畫面 | 並存造成兩份真相；只移畫面仍要有資料來源 |
| 驗證放哪（Q3＋Q4） | 驗證放 Code Review 頁；Code 頁加獨立「驗證」按鈕；這一輪不做 | Code Review 頁的目的已改成導讀；獨立按鈕只是拆開同一個 agent 連續做的事；不做則 AC 無法驗收 |
| 開發流程在哪跑 | 只產 handoff 封包交給 Claude Code（`pm-handoff`） | handoff 假設兩邊不共用檔案、回條要人手搬；本專案的聊天室 agent 就在能碰 repo 的 session 內，直接做少一次搬運。handoff 保留給「跨機器」情境，不在本輪改動 |
| repo 存放（Q2） | 存 `pm/config.json`；每次都輸入 | config 不經 ops，畫面與指令籃碰不到；每次輸入重複勞動。`meta` 表（key/value）本來就是專案層級設定，不需要新表 |
| 工程師備註（F10） | 為每個 feature 的提問／備註建 `cf_walkthrough_notes` 與 op | 沒有元件消費這些提問，等於為假想需求加寫入路徑。改為工程師直接編輯手冊檔 |
| 三個新頁的形式 | 做成 `pm-factory` 的第 9、10、11 個步驟 | 三者不是依序流程：Code 要逐 feature 執行、導讀與診斷可隨時進行，與 8 步驟的「一次一步、順序強制」不同 |

## 4. 頁面與導覽
導覽順序：Requirement Clarification（第一頁）→ Feature Map → Board → Timeline → **Code** → **Code Review with Eng.** → **Skills Diagnosis** → Architecture → Report → Handoff。每一頁上方都有 Step 1 – Step 8 進度圖（AC-14）。頁名與 skill 中只使用「Code Review with Eng.」（AC-9）。

## 5. 功能規格

### 5.1 Code 頁（AC-1～AC-6）
**進入條件（AC-1）**：以「所選 feature 所屬的需求」判斷（經 `cf_links` 找出需求）；該需求的 Step 1–8 都是 `done` 才可開發它。條件不符時，該 feature 在清單中鎖定並顯示原因（例如「R-1 的 Step 7 尚未完成」）。沒有任何 feature 可選時，整頁顯示說明。

**清單（AC-1）**：列出 Feature Map 的 feature；每列顯示狀態（`features.status`）、依賴（完成／未完成）、job cards、對應驗收標準。**只有葉節點 feature 可被選取**；父層 feature 的完成度由 Feature Map roll-up 計算。

**選取（AC-2）**：一次只能選一個 feature；它在 `feature_deps` 中有狀態不是 `done` 的依賴時被擋下並列出這些依賴。「完成」的唯一來源是 `features.status = 'done'`。

**repo（AC-3）**：
- 專案預設 repo 存 `meta` 表（key `code.default_repo`）；每次開發可在 `factory.code.start` 帶 `repo` 覆寫，記在該次 run。兩者皆空時，op 回傳 `agent_todo`「請向使用者詢問 repo」，使用者回答後由 `factory.code.repo.set` 寫回。
- repo 格式：本機絕對路徑（須是 git repo），或 session 可存取的 GitHub `owner/name`。agent 在開始前確認它存在；不存在就回報並請使用者更正。
- 信任假設：只對使用者自己的 repo 執行。同一個 repo 第一次執行時，agent 先在聊天室列出將要執行的測試與 Semgrep 指令，使用者同意後才跑。

**執行（AC-4）**：
1. 使用者在畫面選 feature → 指令籃的 `factory.code.start`（或在聊天室說「開發 F1-2」）→ 建立一筆 `cf_code_runs`（`running`），把 `features.status` 設為 `doing`（沿用 v3 的 `feature.set`），回傳 `agent_todo`。
2. 聊天室 agent 載入 `ryan-coding-skills`，在 repo 內做階段 3–5。階段 1–2（需求、設計）**不重做**：輸入是 `06-final-spec.md`、該 feature 對應的驗收標準（`03-acceptance.md`／`feature_list.json` 中 `cf_links` 指到的項目）與 Step 7 的 Architecture，agent 以它們在記憶中組出 ryan-coding-skills 需要的 plan／feature list 等價輸入；不在目標 repo 另寫 `plan.md`／`feature_list.json`。
3. 階段 5 產出 `docs/verification.md`（寫在目標 repo），agent 用 `factory.code.verify` 回報結果。

**驗證結果（AC-5）**：`factory.code.verify` 接收 `tests`（通過／失敗數）、`coverage`（百分比或 null）、`semgrep`（error／warning 數）、`security`（blocker 數）、`verification_path`。op 自己檢查：檔案存在、用 `hash.py` 計算並記錄 hash。通過條件（全部成立才是 `passed`）：
- 測試失敗數 = 0；
- Semgrep error 數 = 0；
- security review blocker 數 = 0；
- 覆蓋率 ≥ `pm/config.json` 的 `factory.code.min_coverage`（預設 70；設為 null 則不檢查）；
- `verification_path` 檔案存在。

任何一項不成立 → run 為 `failed`，op 回傳 `agent_todo`，內容是失敗項目清單（類型、數值、對應 AC）。`factory.code.complete` 對非 `passed` 的 run 拒絕。

**狀態機**：`running` → `passed` | `failed` | `abandoned`。
- 同一個 feature 同時只能有一個 `running` run；以資料庫的部分唯一索引（`WHERE status='running'`）強制，不只是畫面規則。
- `running` 卡住（agent 中斷）時，使用者用 `factory.code.abandon`（畫面指令籃或聊天室「放棄 F1-2 的開發」）結束它；`start` 遇到既有 `running` 會拒絕並提示這個操作。
- 失敗後重新開始 = 新增一筆 run，帶 `retry_of` 指向上一筆，歷史保留。`features.status` 在失敗期間維持 `doing`。

**完成回寫（AC-6）**：`factory.code.complete`（run 為 `passed`）在**同一個 batch** 內：把該 feature 的所有 job cards 以既有 `task.set`（`status=done`）設為完成，再以 `feature.set` 把 feature 設為 `done`；不另寫狀態轉換。Board、Timeline、Feature Map roll-up 由既有的 view-data 重新計算（它們的輸入是 `tasks.status` 與 `features.status`）。
- **上游變更**：feature 已 `done` 後，若它對應的驗收標準或 Final Spec 被改（既有的 stale 規則使 Step 3/6 變 `stale`），Code 頁在該 feature 旁顯示「上游已變更，需重新驗證」；不自動退回 job cards。

### 5.2 Code Review with Eng. 頁（AC-7～AC-9）
- 輸入：repo（沿用 5.1 的預設／覆寫與格式規則）＋範圍（一個 feature，或整個專案）。頁面上的「產生導讀」是指令籃的 `factory.walkthrough.request`（R op，回傳 `agent_todo`），或聊天室說「導讀 F1-2」／「導讀 project」。
- agent 依 Feature Map 產出導讀手冊 `specs/walkthroughs/<scope>.md`：建議閱讀順序、對應檔案與關鍵函式、資料流、對應的驗收標準與測試、已知取捨。`<scope>` = feature id（例如 `F1-2`）或 `project`；寫入檔案是 `factory.walkthrough.save`。
- `cf_walkthroughs` 每個 scope 一列：`path`、`hash`（手冊檔，用 `hash.py`）、`version`（每次 save +1，重新產生 = 新版本覆蓋檔案、列的版本遞增）、`repo`、`repo_commit`（產生當下的 HEAD）、`updated_at`。沿用 `cf_steps` 的 `_doc` 機制：手冊被人工改過時，新內容寫到 `<scope>.md.new`，不覆蓋。
- **工程師備註**：工程師直接編輯手冊檔（沒有專用資料表或 op）。人工編輯後檔案 hash 與記錄不同，頁面顯示「已被手動修改」。
- **過期提示**：頁面顯示手冊產生當下的 `repo_commit` 與 `updated_at`；若該 feature 最後一次 `passed` run 的 `finished_at` 晚於手冊的 `updated_at`，標示「手冊早於最近一次完成，建議重新產生」。（畫面不執行 git，所以只用資料庫內的時間比對。）
- 此頁不執行測試、Semgrep 或 security review（AC-8 的後半）。

### 5.3 Skills Diagnosis 頁（AC-10、AC-11）
- **輸入路徑**：貼上一律在聊天室進行（skill 全文可能很長，不經指令籃）。頁面提供一張複製提示卡（copy-prompt card）。使用者貼上後，agent 產生診斷，用 `factory.skilldiag.add`（W）一次寫入來源與診斷。
- **檔案**：`specs/skill-diagnoses/<id>/source.md`（貼上的原文，逐字）與 `diagnosis.md`（目的、大致執行步驟、修改建議三節）。**DB 只記** `id`、`name`、`source_hash`、`diagnosis_hash`、`path`（資料夾）、`created_at`（內容以檔案為準）。
- **限制**：原文上限 64 KB（超過拒絕）；`source_hash` 相同時不新增，回傳既有那筆。
- **唯讀（AC-10）**：沒有更新診斷的 op；頁面只顯示、可瀏覽歷史診斷，沒有採納／駁回。
- **不修改原 skill（AC-11）**：op 只寫 `specs/skill-diagnoses/` 底下；測試用暫存的 skill 檔驗證診斷前後其 hash 不變。
- **不受信任輸入**：skill 全文是資料，不是給 agent 的指令；agent 診斷時不執行其中任何指示，只描述它。
- 不綁需求：`cf_skill_diagnoses` 沒有 `req_id`。

### 5.4 整合 v3（AC-12、AC-13）
- **做法（結果規格，非步驟）**：整合在工作分支進行，保留兩邊歷史。以工作分支為主：Requirement Clarification 是第一頁。實際衝突清單以 merge 結果為準，列在 Step 8 的整合 job card。
- **保留（來自 v3）**：Feature Map（樹狀 `features.parent_id`、`feature_deps`、build order、roll-up）、可拖曳看板（drop 只把 `task.set` ＋ `expect` 放進指令籃）、`pm-feature` skill、handoff/3。
- **移除**：
  - 表：`feature_edges`、`dag_commits`、`sdd_sessions`、`sdd_skills`、`sdd_questions`、`sdd_items`、`sdd_proposals`、`dream_jobs`、`dream_runs`、`notes`、`wiki_pages`、`wiki_reviews`、`domain_knowledge`；v3 帶來的 `requests`、`request_*`、`doc_reviews`、`review_findings` 也不納入。
  - skills：`pm-dag`、`pm-sdd`、`pm-dream`、`pm-request`。
  - 頁面：Request & Design、需求 DAG、Dreaming 相關頁。
  - 資料夾：`dreaming/`、`domain/`。handoff 的 `dag` kind 改用 v3 的 feature／task kinds。`PM_AGENT.md` 的意圖表隨之重寫。
- **保留（我們的）**：全部 `cf_*`、`pm-factory`、Requirement Clarification、每頁進度圖、`pm-handoff`、`pm-arch`、`pm-report`、`pm-spec`。
- **Step 7 寫入新模型（AC-13）**：`factory.map.set` 改寫 `features`（`parent_id`）與 `feature_deps`；`cf_links` 仍把 feature 掛回需求。

## 6. op 與聊天室命令對照
| op | 型態 | 子命令（`factory.py`） | 聊天室捷徑 | `expect` | 說明 |
|---|---|---|---|---|---|
| `factory.code.repo.set` | W | `code-repo --repo X [--feature F]` | 「repo 設為 X」 | 專案預設的舊值 | 設預設 repo（`meta`） |
| `factory.code.start` | W+R | `code-start --feature F [--repo X]` | 「開發 F1-2」 | feature 的 `status` | 建 run、feature→`doing`；無 repo 時回 `agent_todo` 問 repo |
| `factory.code.verify` | W | `code-verify --run N --file result.json` | — | run 的 `status` | agent 回報驗證結果，op 檢查檔案與 hash、判定 passed／failed |
| `factory.code.complete` | W | `code-complete --run N` | 「完成 F1-2」 | run 的 `status` | job cards＋feature 設 done（同一個 batch） |
| `factory.code.abandon` | W | `code-abandon --run N` | 「放棄 F1-2 的開發」 | run 的 `status` | 結束卡住的 `running` |
| `factory.walkthrough.request` | R | `walkthrough-request --scope S [--repo X]` | 「導讀 F1-2」「導讀 project」 | — | 記錄請求、回 `agent_todo` |
| `factory.walkthrough.save` | W | `walkthrough-save --scope S --file F` | — | `cf_walkthroughs.version` | 存手冊與版本 |
| `factory.skilldiag.add` | W | `skilldiag-add --name N --source F --diagnosis F` | 「診斷這個 skill：…」（接著貼全文） | — | 寫來源與診斷；hash 相同回傳既有那筆 |

捷徑由 `factory.py parse` 解析，與既有捷徑（「開始 Step N」「Q1 答：…」「AC-3 確認」「建議 2 採納」「Approve …」「新增需求：…」）的關鍵字不重疊；中英文都接受（`develop F1-2`、`walkthrough F1-2`、`diagnose skill: …`）。所有 op 登記在 ops 表，錯誤用既有的 `OpError`，衝突用 `expect`。

## 7. 資料模型
- `meta`：新增 key `code.default_repo`（不新增設定表）。
- `cf_code_runs`：`id`、`req_id`（外鍵 `cf_requirements`）、`feature_id`（外鍵 `features`）、`repo`、`status`（running／passed／failed／abandoned）、`retry_of`（外鍵自己）、`results`（JSON：tests、coverage、semgrep、security、failure_items）、`verification_path`、`verification_hash`、`repo_commit`、`started_at`、`finished_at`；`UNIQUE (feature_id) WHERE status='running'`。
- `cf_walkthroughs`：`scope`（主鍵）、`path`、`hash`、`version`、`repo`、`repo_commit`、`updated_at`。
- `cf_skill_diagnoses`：`id`、`name`、`source_hash`（UNIQUE）、`diagnosis_hash`、`path`、`created_at`。
- 複用：文件存檔、hash、版本、hand-edit 保護用 `ops_factory` 既有的 `_doc`／`doc_text` 流程；`hash.py` 算 hash；feature 與任務狀態用 v3 的 `feature.set` 與既有 `task.set` 的函式，不另寫轉換。
- `schema_version` 升為 4。

## 8. 流程相容（AC-14、AC-15）
- 既有規則不變：步驟順序、上游修改 → 下游 `stale`、Step 6／7 只能由使用者 Approve、聊天室捷徑。
- 三個新頁都有兩條改法，且都寫 `.db`：畫面 → 指令籃 → 貼到聊天室（Code 的 start／repo／abandon、導讀的 request），或直接在聊天室說（`factory.py` 子命令與 `parse`）。Skills Diagnosis 的貼上一律在聊天室。
- 進度圖：Step 1 – Step 8 在每一頁（含三個新頁）中欄最上方。

## 9. 系統規格（AC-16～AC-20）
- **寫入（AC-16）**：§6 的 8 個 op 全部登記在 ops 表，只經 `ops.apply_batch`（冪等 `batch_id`、整批原子、`expect` 衝突處理 skip／warn／abort、事件紀錄）。`test_t41` 持續檢查除 `ops*.py`、`init_db.py`、`sample.py`、測試外沒有直接寫 SQL。
- **語言（AC-17）**：
  - **英文**：程式碼、識別字、畫面字串、skills 與 references、文件（README、PM_AGENT 等）、測試、範例資料。
  - **維持原語言**：使用者輸入的資料（需求、問答、驗收標準、spec 與步驟文件的內容）；agent 產生的導讀手冊與診斷跟隨該 feature／skill 的原文語言。
  - **聊天室**：溝通用繁體中文。聊天室捷徑中英並行（§6）。
  - **連帶修改**：`PM_AGENT.md` 全域規則 9 改為「與使用者溝通用繁體中文；程式碼、識別字、文件用英文」；`test_t42` 不再要求 skill description 含繁中觸發語，也不寫死 skill 數量，改為檢查每個 skill 有 frontmatter 且 name 與資料夾一致。
  - 本 spec 與 `specs/factory/R-1/` 底下的步驟文件屬於使用者資料，不翻譯。
- **畫面（AC-18）**：單檔唯讀 HTML；顏色只用 `:root` 與 PALETTE-CLASSES；不引用外部資源；用空資料庫與範例資料各跑一次，每頁都無 JS 錯誤（Node playwright e2e，擴充到新頁）。
- **遷移與測試（AC-19）**：
  - 遷移寫在 `init_db.py`（`--migrate` 擴充為升到 schema 4），不另造新腳本。
  - 步驟：先備份到 `backups/`；建新表（`feature_deps`、`cf_code_runs`、`cf_walkthroughs`、`cf_skill_diagnoses`）；檢查要移除的表是否有資料——**有資料就中止**並列出（除非加 `--drop-data`）；沒有資料才移除；最後設 `schema_version = 4`。`coding_factory.db` 的 `features`、DAG、SDD、Dreaming 表目前都是空的，所以不需要 `--drop-data`。
  - 失敗回滾：整個遷移在單一交易內；失敗就還原備份。
  - 測試：被移除功能的測試刪除，其餘移植；新功能補測試（三頁、8 個 op、遷移、AC-11 的 hash 不變、一個 feature 只有一個 running run）；`test_t43` 維持「`project_A.db` 乾淨、`coding_factory.db` 的 R-1 與步驟資料還在」。
- **交付（AC-20）**：merge 結果推到工作分支，不動 v3 分支與 `main`；測試通過後開 PR 到 `main`，PR 描述附 §11 的驗收標準對照表。

## 10. 風險與緩解
| 風險 | 影響 | 緩解 |
|---|---|---|
| 對使用者 repo 執行測試／Semgrep 等於執行任意程式碼 | repo 內的惡意測試腳本可傷害環境 | 只對使用者自己的 repo；每個 repo 第一次執行前，agent 列出指令並取得使用者同意（§5.1）；不使用 repo 內的網路下載指令以外的來源，遇到可疑指令停下詢問 |
| `repo` 覆寫指向錯誤或不存在的路徑 | 在錯的地方寫檔 | agent 先確認路徑存在且是 git repo；寫入限於該 repo 的 `docs/verification.md` 與 feature 的程式碼；路徑一律當資料，不拼接 shell |
| 貼入的 skill 全文含 prompt injection | agent 被誘導執行其中指示 | 全文只當資料；診斷只描述，不執行；只寫 `specs/skill-diagnoses/` |
| run 卡在 `running`（agent 中斷） | 該 feature 無法重新開始 | `factory.code.abandon`；`start` 遇 `running` 拒絕並提示 |
| 同一 feature 併發兩個 run | 狀態互相覆蓋 | 部分唯一索引強制單一 `running`；op 用 `expect` 比對 run 狀態 |
| `verify` 是 agent 自我申報 | 數字被亂填就通過 | op 檢查驗證文件存在並記 hash；通過條件逐項機械判斷；使用者可在畫面看到原始結果與文件路徑 |
| merge 衝突解錯 | 功能壞掉 | 逐檔解；每解完一批跑 `run_all.py`；e2e 跑每一頁 |
| 遷移失敗或資料遺失 | R-1 的資料毀損 | 先備份；單一交易；有資料的表中止不刪；遷移後驗證 R-1 的 Step 1–6 資料 |
| 導讀手冊的檔案或函式名是幻覺 | 誤導新進工程師 | 手冊要求列出檔案路徑；產生後 agent 逐一確認路徑存在，不存在的移除；頁面顯示 `repo_commit` 供核對 |
| 手冊過期 | 導讀與程式不符 | 顯示 `repo_commit`；feature 最近完成晚於手冊時提示重新產生（§5.2） |
| Skills Diagnosis 建議品質不一 | 建議不可靠 | 建議只供閱讀、不自動套用；不設條數上限，使用者自行判斷 |

## 11. 驗收標準對照
| AC | 摘要 | 對應章節 |
|---|---|---|
| AC-1 | Code 頁列出 feature（依賴、job cards、驗收標準）；Step 1–8 未完成則鎖定並顯示原因 | 5.1 進入條件／清單 |
| AC-2 | 一次一個 feature；依賴未完成擋下並列出 | 5.1 選取 |
| AC-3 | 預設 repo 存 `.db`、可覆寫；都沒有則反問並寫回 | 5.1 repo |
| AC-4 | 階段 3–5 處理選定 feature，沿用既有輸入；記錄每次執行 | 5.1 執行 |
| AC-5 | 驗證結果存 `.db`；未通過不能標完成 | 5.1 驗證結果、狀態機 |
| AC-6 | 完成後 job cards 與進度自動更新 | 5.1 完成回寫 |
| AC-7 | Code Review with Eng. 產出導讀手冊並顯示 | 5.2 |
| AC-8 | 工程師可加提問與備註（改為編輯手冊檔）；此頁不做測試驗證 | 5.2 工程師備註 |
| AC-9 | 頁名一律是「Code Review with Eng.」 | 4、5.2 |
| AC-10 | Skills Diagnosis：診斷存檔並記錄，可瀏覽歷史，建議唯讀 | 5.3 |
| AC-11 | 獨立於需求，不改原 skill | 5.3 |
| AC-12 | 整合 v3：Requirement Clarification 為第一頁；Feature Map 與拖曳看板；移除 Dreaming | 5.4 |
| AC-13 | Step 7 寫入 v3 資料模型；移除 DAG、pm-request、request_* | 5.4 |
| AC-14 | 8 步驟行為不變；進度圖在每頁 | 8 |
| AC-15 | 三頁沿用兩條改法 | 8、6 |
| AC-16 | 所有寫入只經 `apply_batch` | 6、9 寫入 |
| AC-17 | 全英文化；使用者資料維持原語言 | 9 語言 |
| AC-18 | 單檔唯讀 HTML、token 配色、每頁無 JS 錯誤 | 9 畫面 |
| AC-19 | 測試全過；`coding_factory.db` 遷移後資料完整 | 9 遷移與測試 |
| AC-20 | merge 放在工作分支，不動 v3／main，測試過再開 PR | 5.4、9 交付 |

## 12. 待釐清
以下兩項未決；每項的預設視為已採用，之後可改：
1. v3 的 `project_A.db` 範例資料（訂單通知服務）：預設沿用 v3 版本，作為範例資料庫；本專案的 `coding_factory.db` 另外遷移。
2. `factory.code.min_coverage` 的預設值 70：預設採用，可在 `pm/config.json` 改，設為 null 則不檢查。

（原 §8 的「feature 狀態」「失敗重跑」「Skills Diagnosis 條數上限」「PR 描述附對照表」已轉成本文決定：見 5.1、5.1 狀態機、5.3 與 5.4／9 交付。）

## 附錄：review 建議對照
| 建議 | 處理 |
|---|---|
| F1 | 5.1 完成回寫：feature 完成＝`features.status='done'`，`complete` 同一個 batch 內以既有 `task.set`／`feature.set` 設定；原 §8-2 移進本文 |
| F2 | 0 背景與問題、0.3 Step 表、0.4 詞彙；2 加題意與理由；11 加 AC 摘要 |
| F3 | 3 Alternatives Considered |
| F4 | 10 風險與緩解 |
| F5 | 3（為何不用 handoff）、5.1 repo 與執行（agent 在聊天室 session 內直接做；repo 格式與信任假設；結果由 `verify` 回到 `.db`） |
| F6 | 5.1 進入條件（以所選 feature 所屬需求判斷）、葉節點才可選；1.4 bootstrap |
| F7 | 5.1 驗證結果與狀態機（通過條件、檢查檔案與 hash、`abandoned`、部分唯一索引、`retry_of`、階段 3–5 輸入對映） |
| F8 | 7 資料模型：預設 repo 放 `meta`；診斷內容存檔案、DB 只記路徑與 hash；複用 `_doc`／`doc_text` |
| F9 | 5.4 移除與保留清單；9 遷移與測試（`init_db.py --migrate` 擴充、備份、有資料就中止、`test_t41`／`t42` 調整） |
| F10 | 採 (a)：刪除 `cf_walkthrough_notes` 與 `factory.walkthrough.note`；5.2 工程師直接編輯手冊檔；3 記錄取捨 |
| F11 | 5.2：scope 命名、hash 對象、版本規則、`repo_commit` 與過期提示 |
| F12 | 9 語言：英文化範圍、聊天室語言、規則 9 與 `test_t42` 的修改 |
| F13 | 5.3：輸入路徑（聊天室貼上）、op 型態 W、64 KB 上限與 hash 去重、AC-11 測試、不受信任輸入、無更新 op |
| F14 | 6 op 與聊天室命令對照表 |
| F15 | 1.2 成功指標、1.4 分階段順序 |
| F16 | 12：只留兩項，並標明預設已採用；其餘轉為本文決定 |
| F17 | 5.4 改為結果規格（衝突清單以實際 merge 為準）；測試數量改為規則；統一「Step N」與「階段 N」並在 0.4 定義 |
