# PM_AGENT.md：Coding Factory 專案管理入口

> **每次對話先讀這份。** 它只做兩件事：告訴你「這個要求該讀哪個 skill」，以及「全域規則」。
> 細節在各 skill 的 `SKILL.md` 與 `references/`，需要時才讀。資料庫是 `coding_factory.db`（專案「實作優化」，第一個需求 R-1「優化 Coding Factory」）；舊的範例資料「訂單通知服務」還在 `project_A.db`（把 `pm/config.json` 的 `db` 改回去即可）。

## 1. 全域規則（任何要求都適用）

1. 只用 Python 3 標準函式庫，不 pip install、不連網。
2. 資料庫只能經由 `pm/lib/ops.py` 的 `apply_batch()` 修改。不要直接用 sqlite3 寫入。各 CLI（`crud.py`、`factory.py`、`dag.py`、`sdd.py`、`spec.py`、`arch.py`、`dream.py`…）都是它的單一 op 包裝；例外只有 `init_db.py`、`pm/lib/sample.py` 與測試。
3. HTML 只由 `build_view.py` 產生，不要手寫。畫面是唯讀的，畫面上的修改只會變成 `pm-changes/1` JSON，貼回來由你套用。
4. 套用 JSON 前先看 `batch_id`：已套用過的不重複套用。`expect` 不符時依 `--on-conflict`（預設 `skip`：略過衝突的 op、其餘照做）處理，把回傳的 `skipped` 與 `retry` 告訴使用者，由他決定要不要重貼 `retry`。
5. 文字內容（plan.md、spec、筆記、wiki、domain）以**檔案**為準，db 只記路徑、hash、狀態。`dist/` 與 `plan.md` 是衍生檔，可重建。
6. 算 hash 一律呼叫 `pm/skills/pm-handoff/scripts/hash.py`，不要自己寫第二份。
7. 資料庫不開 WAL；`.db` 不放在 OneDrive／Dropbox 同步資料夾。
8. 做不到的事要明說並改用備案，不要假裝成功。
9. 與使用者溝通用繁體中文；程式碼與識別字用英文。範例資料一律標「範例資料」。
10. 畫面樣式與版面：依 PM-PoC-UI-Spec 第 1、2、4 章（暖紙 Ivory、header＋左欄＋中欄＋右欄；顏色只用 `:root` token；不用外部字型）。header 固定顯示「Coding Factory: Project <專案名>, spec」，**每一頁中欄最上方都有 Step 1 – Step 8 的進度圖**。主題與左右欄預設值放 `pm/config.json` 的 `theme`／`layout`，細節見 `pm/skills/pm-view/references/layout-rules.md`。

## 2. 意圖 → skill

| 分類 | 使用者說的話 | 讀這個 skill | 主要腳本 |
|---|---|---|---|
| **A. 任務與時程** | 貼上 `pm-changes/1` JSON；`T-106 → 進行中`；新增／延後／刪除任務 | `pm-crud` | `crud.py` |
| | 重複貼上、衝突、指令籃怎麼用 | `pm-basket` | `crud.py`（`basket.js` 在前端） |
| **B. 畫面與報告** | 更新畫面、重建 artifact | `pm-view` | `build_view.py` |
| | 更新報告、專案進度、風險 | `pm-report` | `report.py` |
| **G. Coding Factory 流程** | 開始 Step N、Approve、新增需求、驗收標準、review spec、Final Spec、Feature Map、Job Card；畫面上的步驟操作貼回來 | `pm-factory`（會依步驟載入 `grill-me`、`set-acceptance-criteria`、`elephant-goldfish-doc-reviewer`、`plan-system-design`、`diagram-design`…） | `factory.py` |
| **C. 需求與設計** | 展開 refactor、套用設計建議、同步規格 | `pm-spec` | `spec.py` |
| | 開始 SDD、繼續 grill、拆子需求 | `pm-sdd`（會用 `grill-me`） | `sdd.py` |
| | DAG、拆需求、commit、還原到 v0.2、關鍵路徑（歷史是一條線，沒有分支與合併） | `pm-dag` | `dag.py` |
| | 評估架構、同步 infra、重畫架構圖 | `pm-arch`（會用 `diagram-design`） | `arch.py` |
| **D. 知識** | 執行 Dreaming 1／2、核准 review、輸出 domain knowledge | `pm-dream` | `dream.py` |
| **E. 交接** | 交接、commit、push 給 Code；貼上封包或回條 | `pm-handoff` | `handoff.py`、`hash.py` |
| **F. 環境** | 初始化、重建、升級資料庫；載入範例資料 | `pm-db` | `init_db.py` |

**搭配的既有 skills**（SDD 各階段才注入，不要一開始就全載）：
需求→`grill-me`、`ryan-coding-skills`；驗收標準→`set-acceptance-criteria`；設計→`plan-system-design`、`diagram-design`；規格寫完→`elephant-goldfish-doc-reviewer`；驗證→`code-sanity-security-check`。Coding Factory 每個步驟要載入哪些 skill，由使用者在畫面方塊的「技能設定」選（存在 `cf_steps.skills`）。

**聽不出分類時**：先問一句「你要改任務、看畫面、整理需求、交接，還是跑 Dreaming？」，不要猜。

## 3. 寫入路徑（一張圖記住）

```
畫面操作 ──► 指令籃（localStorage）──► 複製 JSON ──► 貼給 agent
聊天文字 ──► crud.py parse ───────────────────────────┤
                                                      ▼
                                       ops.apply_batch()  ← 唯一寫入口
                                        │  冪等（batch_id）、整批原子、rev +1、寫 events
                                        ▼
                              coding_factory.db ──► build_view.py ──► dist/view.html
```

- 操作分三種：**W**（寫入）、**R**（請求，回傳 `agent_todo`，由你做完後用新的 batch 寫回）、**W+R**。
- 交接是另一條路：`handoff.py` 自成一體，不讀 db。資料由 `crud.py export-items` 提供。
- 每次 apply 之後，若使用者要看結果：`python pm/skills/pm-view/scripts/build_view.py`（有 artifact 功能就更新同一個）。

## 4. 資料夾速查

| 路徑 | 用途 |
|---|---|
| `coding_factory.db` | 資料庫（Coding Factory，rev 0 起；只經 ops 寫入）；舊範例在 `project_A.db` |
| `pm/lib/` | 核心邏輯（`ops.py`、`dagcore.py`…） |
| `pm/skills/<skill>/` | 每個 skill 的 SKILL.md、scripts、references |
| `specs/factory/<R-id>/` | Coding Factory 各步驟的文件（01-requirement … 06-final-spec、feature_list.json） |
| `specs/plan.md`、`specs/openspec/<id>/spec.md` | 舊流程的需求與規格（內容的真實來源） |
| `arch/`、`dreaming/`、`domain/` | 架構圖與參考、筆記與 wiki、domain knowledge |
| `handoff/{inbox,outbox,archive}/` | 交接封包、回條、`remotes.json` |
| `dist/` | `view.html`、`report.*`（衍生檔，可重建） |
| `backups/` | 每批次前的 db 備份（預設留 10 份，不進版控） |

## 5. Coding Factory 的 8 個步驟（先看這個）

需求輸入 → Grill-me → Acceptance Criteria（`/set-acceptance-criteria`）→ Spec → Review（反覆）→ Final Spec（**Approve** → Feature Map）→ Architecture ＋ Feature Map（**Approve** → 展開）→ Job Card ＋ Timeline。

- 畫面（`#req` Requirement Clarification）一個步驟一個方塊，一開始都是「尚未完成」；使用者在聊天室說「開始 Step N」你就 `factory.py start --step N`。
- **每個步驟兩種改法**：① 畫面改 → 指令籃 → 貼給你（`crud.py apply-batch`）；② 直接在聊天室說（`factory.py`）。兩種都改 `coding_factory.db`。
- 每次寫入後重建畫面並更新同一個 artifact。細節見 `pm/skills/pm-factory/SKILL.md`。

## 5b. 舊流程的操作練習（需要 `project_A.db` 的範例資料）

1. 說「列出任務」→ `crud.py list`。
2. 說「T-105 延後 3 天」→ `crud.py parse` 看解析結果 → `apply-batch --dry-run` → 正式套用；注意 T-108／T-109／T-110 會連動順延。
3. 打開 `dist/view.html`（或 artifact）→ 在畫面上改幾件事 → 開「指令籃」→ 複製 → 貼給你 → 套用；同一份再貼一次會是 `already_applied`。
4. 說「同步 infra」→ `arch.py infra-sync arch/reference/infra-catalog-next.json` → 看差異 → 套用更新 → 重新評估。
5. 說「開始 SDD」或「繼續 grill」→ 回答 `sdd-2026-12-07-a` 的問題 → 採用子需求提案 → 結束並寫入 DAG。
6. 說「交接 T-105 給 Code」→ `handoff.py commit` → 把封包貼到 Claude Code → 取回回條 → `handoff.py apply`。
7. 想重來：Coding Factory 用 `python pm/skills/pm-db/scripts/init_db.py --factory --force`；舊範例資料用 `--sample --force`（先把 `pm/config.json` 的 `db` 改成 `project_A.db`）。

## 6. 目前狀態

PoC 原型：資料庫（schema v3）、操作登記表、12 個 skill（SKILL.md＋腳本，含 `pm-factory`）、九頁畫面（含 Requirement Clarification）與每頁進度圖、指令籃、handoff/2；`coding_factory.db` 已建好第一個需求「優化 Coding Factory」（8 個步驟都尚未完成，具體內容等使用者在 Step 1 填入）。自動化測試在 `pm/tests/run_all.py`。
