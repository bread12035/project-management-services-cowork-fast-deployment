# Goldfish Review Report（round 1，階段 5–7）

**Target:** `specs/factory/R-1/04-spec.md`（spec v1，全文；沒有實作計畫章節，故不跑階段 9；階段 8 於 spec 修訂後執行）

## Reviewer Status

| Stage | Reviewer | Status |
| --- | --- | --- |
| 5 | Zoom Out | completed（Context Sufficiency: pass） |
| 5 | Inventive Catalyst | completed（3 個 Major，僅供參考） |
| 6 | Comprehension | completed（複述見下） |
| 7 | Design Critic | completed |
| 7 | Structural | completed |
| 7 | Style | completed |
| 8 | Zoom Out（Intermediate） | not run（待 spec 修訂後執行） |
| 9 | Implementation Readiness | skipped（沒有實作計畫章節） |

每個 Goldfish 都是新派的唯讀 subagent，輸入只有 prompt 規定的檔案與標準，沒有對話內容。各 Goldfish 的完整原文報告留在本 session 的 subagent 回報中；本檔是合併、去重後的結果，並標明提出者（Reviewer Lens）。

## 階段 6 複述（Comprehension）

- **What this proposes**：Code 頁（選 feature、agent 用 ryan-coding-skills 階段 3–5 完成並回寫 job cards）、Code Review with Eng. 頁（依 Feature Map 產出導讀手冊，工程師可加提問與備註）、Skills Diagnosis 頁（貼 skill → 目的、步驟、建議，唯讀）、merge v3 分支（以 Coding Factory 為主，保留 Feature Map／拖曳看板／全英文，移除 Dreaming、DAG、pm-request、Request & Design）。
- **How the existing system works, per this document**：文件沒有一段描述現況；Goldfish 只能從「保留／移除」清單反推出 Step1–8 流程、`cf_*` 表、單一寫入口 `ops.apply_batch`、兩條改法、單檔唯讀 HTML。這本身就是 finding（見 F2）。

## Prioritized Findings（合併後）

### F1 「feature 完成」的定義自相矛盾 — Blocker
* **Reviewer Lens:** Zoom Out、Design Critic、Comprehension、Catalyst（備註）
* **Affected Scope:** §4.1 AC-2／AC-6、§8-2
* **Finding:** AC-6 寫「feature 狀態更新」，§8-2 預設「不擴充 feature 狀態」；依賴「完成」看哪個欄位沒寫，AC-2 的擋下條件與 AC-1 的清單欄位無法實作。`complete` 直接設 job cards 為 done，但 `ops_task.task_set` 已有 done／pct 規則，spec 沒說是否複用。
* **Recommendation:** 寫成決定：feature 完成＝其所有 job cards 為 done（派生值）；`complete` 在同一個 batch 內呼叫既有 `task.set`，不另寫狀態轉換；§8-2 移進本文。

### F2 沒有現況、問題陳述與詞彙；AC／Q 只有編號 — Blocker
* **Reviewer Lens:** Comprehension、Structural、Design Critic、Zoom Out、Style
* **Affected Scope:** §1、§2、§7、全文
* **Finding:** 沒有 Problem Statement；Step1–8、R-1、Feature Map、job cards、指令籃、`agent_todo`、v3、DAG、Dreaming 等專案術語沒有定義；§7 只把 AC 對回章節而沒有 AC 內容；§2 只有 Q 的結論沒有題目。
* **Recommendation:** 加「背景與問題」（現況→痛點→本輪改變）、Step1–8 表、詞彙表；§7 表加 AC 一行摘要；§2 表加題意與理由。

### F3 缺 Alternatives Considered — Blocker
* **Reviewer Lens:** Structural、Design Critic
* **Affected Scope:** §2、§4.4
* **Finding:** 各決定都沒寫被考慮與被拒絕的選項及理由（merge vs rebase／cherry-pick；採用 v3 模型 vs 兩模型並存；Code 頁內建流程 vs 只產 handoff 封包；repo 存 `.db` vs `pm/config.json`）。
* **Recommendation:** 新增 Alternatives Considered 章節，每個決定 2–3 個選項與具體拒絕理由。

### F4 缺 Risks & Mitigations — Blocker
* **Reviewer Lens:** Structural、Design Critic
* **Affected Scope:** 全文
* **Finding:** 沒有任何風險章節。已看得到的風險：遷移失敗與資料遺失、merge 解錯、對使用者 repo 執行測試／Semgrep（等於執行任意程式碼）、`repo` 覆寫沒有驗證、貼入的 skill 全文是不受信任輸入、`running` run 卡死、併發 run。
* **Recommendation:** 新增獨立章節，逐項寫緩解。

### F5 Code 頁的執行機制與既有 Cowork↔Code 交接（pm-handoff）的關係沒交代 — Major
* **Reviewer Lens:** Zoom Out、Design Critic
* **Affected Scope:** §4.1 AC-3／AC-4、§4.2
* **Finding:** README／PM_AGENT 的設計是 Cowork 規劃、寫程式經 handoff 交給 Claude Code。spec 沒說 agent 在哪跑、repo 是路徑／URL／分支、Cowork 工作資料夾外的 repo 能否讀寫、結果（測試數、覆蓋率）如何回到 `.db`。
* **Recommendation:** 決定 Code 頁是否為 handoff 的前端；寫出 Start → complete 的端到端資料流與每一步由誰執行；定義 `repo` 格式與驗證。

### F6 進入條件循環與多需求泛化 — Major
* **Reviewer Lens:** Comprehension、Design Critic、Catalyst、Zoom Out
* **Affected Scope:** §1、§4.1 進入條件（AC-1）、清單（AC-2）
* **Finding:** 「R-1 的 Step 1–8 都 done」才開放 Code 頁，但 Code 頁是 R-1 的交付物（bootstrap）；Step 8 是什麼沒定義；寫死 R-1，不適用其他需求；父層 feature 能否被選沒寫；整頁鎖定與 per-feature 依賴擋下是兩層機制。
* **Recommendation:** 進入條件改為「所選 feature 所屬需求的 Step 1–8 done」；只有葉節點 feature 可選；寫出 R-1 自身的 bootstrap 方案（三頁完成前用既有方式開發）。

### F7 code run 狀態機與驗證條件 — Major
* **Reviewer Lens:** Zoom Out、Design Critic、Catalyst、Style
* **Affected Scope:** §4.1 AC-4／AC-5
* **Finding:** 「任何一項失敗」沒有判準（覆蓋率門檻、Semgrep／security review 等級）；`verify` 是 agent 自我申報，沒有檢查檔案存在與 hash；`running` 沒有放棄出口；單一 running run 只是畫面規則；失敗內容沒有轉成下一步動作；ryan-coding-skills 階段 4–5 依賴 plan.md，spec 說不重寫，沒有對映。
* **Recommendation:** 狀態機 running → passed｜failed｜abandoned；通過條件寫成可機械判斷（驗證文件存在＋hash 相符＋測試無失敗＋blocking 等級的發現為 0；數值門檻明寫）；DB 層強制同一 feature 只有一個 running；寫出階段 3–5 吃 Final Spec＋AC 的輸入對映。

### F8 資料模型沒對齊既有 pattern，且違反「文字以檔案為準」 — Major
* **Reviewer Lens:** Zoom Out、Comprehension、Style、Design Critic
* **Affected Scope:** §4.1 `cf_settings`／`cf_code_runs`、§4.2 `cf_walkthroughs`、§4.3 `cf_skill_diagnoses`
* **Finding:** 為一個預設 repo 新增 `cf_settings`，而 `meta` 已可存；診斷的 purpose／steps／suggestions 存進 DB，與 PM_AGENT「內容以檔案為準」及 `cf_walkthroughs` 不一致；`source_path` 與 `source.md` 語意重複；`save`／`hash`／版本流程沒說是否複用 `_doc`／`doc_text`。
* **Recommendation:** 預設 repo 放 `meta`（`code.default_repo`）；診斷整份寫成 `diagnosis.md`，DB 只記 id、name、source_hash、path、created_at；明寫複用 `_doc`／`doc_text`。

### F9 移除範圍與遷移的波及面沒列 — Major
* **Reviewer Lens:** Zoom Out、Design Critic、Comprehension
* **Affected Scope:** §4.4、§6 AC-19
* **Finding:** 沒列刪除清單（檔案／表／op／skill）；Dreaming 的表（`dream_*`、`notes`、`wiki_*`、`domain_knowledge`）沒提；pm-sdd／pm-spec／pm-dag／pm-dream、handoff 的 `dag` kind、PM_AGENT 意圖表依賴這些；`init_db.py --migrate` 只補缺表，做不到改模型與刪表；`test_t41`／`test_t42` 需調整；沒有回滾。
* **Recommendation:** 列刪除／保留清單與下游引用處理；寫明遷移機制（沿用 `--migrate` 的擴充與 `backups/`）、`test_t41`／`t42` 調整、`request_*` 資料處理（丟棄或封存）。

### F10 Code Review with Eng. 的提問與備註沒有消費者 — Major
* **Reviewer Lens:** Zoom Out、Design Critic、Style、Comprehension
* **Affected Scope:** §1「不在範圍」、§4.2 `cf_walkthrough_notes`
* **Finding:** `question` 存了沒人回答，與「不做互動問答」邊界模糊；多一張表、一個 op、一份 UI。
* **Recommendation（需使用者決定）：** 刪除 `cf_walkthrough_notes` 與 `factory.walkthrough.note`（工程師直接編輯手冊檔當備註）；或保留並明寫「`question` 只是儲存的文字，agent 不回答」。

### F11 導讀手冊的命名、hash、版本與過期 — Major
* **Reviewer Lens:** Catalyst、Comprehension、Zoom Out、Design Critic
* **Affected Scope:** §4.2
* **Finding:** `<scope>` 命名規則、hash 對象、版本遞增與重新產生是覆蓋或新增、手冊與程式脫鉤時沒有訊號、筆記與手冊版本綁定。
* **Recommendation:** 定義命名（feature id／`project`）、hash 對象（手冊檔）、重新產生＝新版本；記錄產生時的 repo commit，頁面顯示「之後有新 commit」即可，不新增 stale 機制。

### F12 語言規則自相矛盾 — Major
* **Reviewer Lens:** Design Critic、Comprehension
* **Affected Scope:** §2 Q8、§5、§6 AC-17
* **Finding:** 全英文與 PM_AGENT 規則 9（與使用者用繁中溝通）、`test_t42`（skill description 含繁中觸發語）、聊天室中文捷徑、本 spec 與步驟文件的語言、agent 產出的導讀／診斷用哪種語言，沒有劃界。
* **Recommendation:** 寫明：程式碼／UI 字串／skills／references／測試／範例資料英文；使用者資料、步驟文件與聊天室溝通維持原語言；聊天室捷徑中英並行；修改 PM_AGENT 規則 9 與 `test_t42`。

### F13 Skills Diagnosis 的輸入路徑與強制機制 — Major
* **Reviewer Lens:** Design Critic、Comprehension、Style
* **Affected Scope:** §4.3
* **Finding:** 「貼上」在唯讀 HTML 上走指令籃還是聊天室未說，op 型態（W／R／W+R）未定；貼入的全文是不受信任輸入；AC-11 沒有測試如何強制；沒有大小上限與去重；「唯讀」的實際約束不明。
* **Recommendation:** 定義輸入路徑與 op 型態；加大小上限與 `source_hash` 去重；AC-11 用「原檔 hash 不變」測試強制；寫明「沒有更新 op、UI 只顯示」。

### F14 op 與聊天室捷徑沒有對照表 — Major
* **Reviewer Lens:** Comprehension、Design Critic、Structural
* **Affected Scope:** §5、§6 AC-16
* **Finding:** 7 個 op 的型態、輸入、`expect` 對象、錯誤沒列；`code-*`、`walkthrough-*`、`skilldiag-*` 子命令與 `parse` 捷徑沒有清單，也沒說與既有捷徑是否衝突。
* **Recommendation:** 加一張 op ↔ 子命令 ↔ 聊天室語句對照表。

### F15 沒有成功指標與分階段順序 — Major
* **Reviewer Lens:** Design Critic、Structural
* **Affected Scope:** §1
* **Finding:** Goals 沒有衡量方式；v3 整合與遷移很可能是最大工作量，沒有先後順序。
* **Recommendation:** Goals 掛回 §7 的驗收標準；加分階段順序（先整合＋遷移，再做三頁）。

### F16 §8 待釐清有阻擋項，且未標明預設已採用 — Major
* **Reviewer Lens:** Zoom Out、Comprehension、Design Critic
* **Affected Scope:** §8
* **Finding:** §8-2 阻擋 AC-6；§8-3（失敗重跑）決定狀態機；§8-4 是 YAGNI 預設；§8-1 的 `project_A.db` 在別處未出現。
* **Recommendation:** 2、3、4 轉為本文決定；§8 只留真正未決的項目，並標明預設視為已採用。

### F17 措辭與形式小問題 — Nit
* **Reviewer Lens:** Style、Structural、Zoom Out、Design Critic
* **Affected Scope:** 多處
* **Finding:** §4.4 把尚未執行的 merge 衝突清單寫成事實、含 `git merge` 指令與分支名（屬實作計畫）；「49 個測試」會過期；「Step1–Step8」與「Step 1–8」不一致；「Step」與「階段」並用未區分；§3「其餘沿用 v3 的頁面」籠統；「絕不」加粗；AC 標記在 4.2–5 不一致；§8-1 標題與內容不符。
* **Recommendation:** 衝突清單改為「預期、以實際 merge 為準」並移到實作計畫；測試數量改為規則；統一寫法；補 AC 標記。

## Traceability

| 合併項 | 來源 Goldfish（階段） |
| --- | --- |
| F1 | Zoom Out F1（5）、Design Critic B3（7）、Comprehension 6/7（6）、Catalyst 備註（5） |
| F2 | Comprehension B1–B4、5（6）、Structural（7）、Zoom Out F2（5）、Style 4（7） |
| F3 | Structural、Design Critic B1（7） |
| F4 | Structural、Design Critic B2／M4／M5（7） |
| F5 | Zoom Out F3（5）、Design Critic M2／M4（7） |
| F6 | Comprehension B2／B3（6）、Design Critic M1（7）、Catalyst 2（5）、Zoom Out F8（5） |
| F7 | Zoom Out F4（5）、Design Critic M3／M8（7）、Catalyst 1（5）、Style 3（7） |
| F8 | Zoom Out F6（5）、Style 2（7）、Comprehension 9（6） |
| F9 | Zoom Out F7／F10（5）、Design Critic M6（7）、Comprehension 10（6） |
| F10 | Zoom Out F5（5）、Design Critic M9（7）、Style 5（7）、Comprehension 8（6） |
| F11 | Catalyst 3（5）、Zoom Out F9（5）、Comprehension 8（6）、Design Critic M9（7） |
| F12 | Design Critic M7（7）、Comprehension 15（6） |
| F13 | Design Critic M5（7）、Comprehension 9（6）、Style 6／7（7） |
| F14 | Comprehension 11（6）、Design Critic M9／N1（7） |
| F15 | Design Critic M10（7）、Structural（7） |
| F16 | Zoom Out F11（5）、Comprehension 12（6）、Design Critic N5（7） |
| F17 | Style 1／2／8／9（7）、Zoom Out F10（5）、Design Critic N2／N3（7）、Structural（7） |

---

# Round 2（階段 8 Intermediate Zoom Out，針對 spec v2）

Reviewer Status：Zoom Out（Intermediate）completed；階段 9 skipped。
結果：13 條（G1–G13）。其中 G1（`_doc` 沒有 `.md.new` 行為）與 G2（現有 `features` 表沒有 `parent_id`；`--migrate` 契約是只加不刪）已由派工者對照原始碼驗證為真。G1、G2 為 Blocker；G3–G8 為 Major；G9–G13 為 Nit。內容見 Step 5 的 review 建議（round 2）。
