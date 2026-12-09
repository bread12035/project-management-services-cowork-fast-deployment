# Coding Factory × Cowork（專案管理 PoC）

把這個資料夾當作 **Cowork 的 working folder**，用對話管理 Coding Factory 的專案：一個需求依序走 **8 個步驟**——需求輸入 → Grill-me → Acceptance Criteria → Spec → Review → Final Spec（Approve）→ Architecture ＋ Feature Map（Approve）→ Job Card ＋ Timeline。
資料全在 `coding_factory.db`（SQLite），畫面是唯讀的 `dist/view.html`（artifact）；**每個步驟都有兩種改法**：畫面上改 → 放進「指令籃」→ 複製貼到聊天室；或直接在聊天室說。兩種都會改 `.db`。

> 目前專案是「實作優化」，第一個需求是 **R-1 優化 Coding Factory**，8 個步驟都還是「尚未完成」，具體需求內容留給你在 Step 1 填入。
> 舊的範例資料（專案「訂單通知服務」，十個任務、需求 DAG、Dreaming…）還在 `project_A.db`；把 `pm/config.json` 的 `db` 改成 `project_A.db`，並設環境變數 `PM_TODAY=2026-12-07`，就能照下面「舊流程」操作看看。想重來：`python pm/skills/pm-db/scripts/init_db.py --factory --force`（Coding Factory）或 `--sample --force`（舊範例）。

## Coding Factory：怎麼走一遍

1. 打開畫面（`dist/view.html` 或 artifact）→ **Requirement Clarification**。header 是「Coding Factory: Project 實作優化, spec」，每一頁上方都有 Step 1 – Step 8 的進度圖。
2. 在左側聊天室說：**「開始 Step 1」**，然後貼上需求。接著依序：Step 2 grill-me（一次一題）→ Step 3 `/set-acceptance-criteria` 產生功能面與系統面驗收標準 → Step 4 整合成 spec → Step 5 review（建議、修改，反覆）→ Step 6 Final Spec，按 **Approve** → Step 7 產生 Feature Map 與 Architecture，再按 **Approve** → Step 8 展開 Job Card 與 Timeline。
3. 每個方塊都有**技能設定**（這一步要用哪些 skill）；Feature Map 會出現在「需求 DAG」、Architecture 在「系統架構」、Job Card 在「看板」與「時程」。
4. 每個步驟的兩種改法：
   - 畫面：按方塊上的「放進指令籃：…」→ 右上「指令籃」→ 複製給 Cowork → 貼到聊天室。
   - 聊天室：直接說「開始 Step 2」「Q1 答：…」「AC-3 確認」「建議 2 採納」「Approve Final Spec」…，Claude 用 `factory.py` 寫入。

```bash
python pm/skills/pm-factory/scripts/factory.py status            # 進度總覽
python pm/skills/pm-factory/scripts/factory.py start --step 1    # 聊天室路徑：開始 Step 1
python pm/skills/pm-view/scripts/build_view.py                   # 更新畫面
```

## 舊流程（需要 project_A.db 的範例資料）

### 開始

1. 把這個 repo 設成 Cowork 的 working folder（或 `git clone` 之後選那個資料夾）。
2. 第一句話：**「請先讀 PM_AGENT.md」**。Claude 會依你說的話找對應的 skill。
3. 只需要 Python 3（標準函式庫，不用安裝任何套件）。

### 實際操作看看（約 15 分鐘）

| 你說 / 你做 | 會發生什麼 |
|---|---|
| 「列出任務」「T-106 的細節」 | `crud.py list`／`show`（唯讀） |
| 「T-105 延後 3 天」 | 先解析、`--dry-run` 預覽，再套用。T-105 結束日 12/17 → 12/22，**T-108／T-109／T-110 連動順延**，T-106／T-107 不動 |
| 「更新畫面」→ 開 `dist/view.html` | 九頁：Requirement Clarification、看板、時程、需求 DAG、SDD Session、系統架構、Dreaming、交接、報告（暖紙 Ivory 三欄版面，左右欄可收合、有專注模式；每頁上方有 Coding Factory 進度圖） |
| 在畫面上改幾件事 → 右下「指令籃」→ 複製給 Cowork → 貼上 | 同一任務多次修改會合併；資料庫被改過的項目會被**跳過並回報衝突**；同一份再貼一次是 `already_applied` |
| 「更新報告」 | 完成度 36%、2 個風險（T-103 等核准 2 天；T-104／T-105 同時改同一份規格） |
| 「同步 infra」 | 讀 `arch/reference/infra-catalog-next.json`（SMTP v2.1、Vault v6）→ 看差異 → 套用 → 受影響的評估標「過期」→ 重新評估 |
| 「繼續 grill」 | `sdd-2026-12-07-a` 還有 6 個問題沒答；回答後記成「已決定」，採用子需求提案，結束時寫進 DAG（自動 commit） |
| 「DAG 關鍵路徑」「還原到 v0.2」 | 關鍵路徑 F2-1 → F1-3 → F4（權重 16）；還原＝新增一個 commit，不改寫歷史 |
| 「核准 review」 | 有衝突的項目必須指定 `keep_new`／`keep_old`／`merged_manually` |
| 「交接 T-105 給 Code」 | 產生 handoff/2 封包（單一程式碼框）。貼到 Claude Code 後它會驗證、套用、做完回傳回條，你再貼回來 |

#### 交接（Cowork ↔ Claude Code）怎麼試

```bash
python pm/skills/pm-crud/scripts/crud.py export-items --to code --task T-105 --kinds spec,dag,tasks,decisions --out /tmp/items.json
python pm/skills/pm-handoff/scripts/handoff.py commit --items /tmp/items.json --to code --message "T-105 交接"
python pm/skills/pm-handoff/scripts/handoff.py bundle      # 輸出可整段貼到 Claude Code 的腳本與說明
```
封包只是文字：兩邊不需要共用檔案系統。封包有 `body_hash`（竄改或貼漏會被擋）與 `stream.parent`（漏了前一個會被擋），收件端的規格若被改過會 `base_mismatch`，不會被覆蓋。

## 資料夾

```
PM_AGENT.md            入口：意圖 → skill、全域規則
coding_factory.db      資料庫（Coding Factory；只經 ops 寫入）。project_A.db＝舊範例資料
pm/lib/                核心：ops.py（唯一寫入口）、dagcore、各領域 ops_*.py
pm/skills/<12 個>/      SKILL.md + scripts + references（pm-factory ＝ Coding Factory 流程）
specs/  arch/  dreaming/  domain/  handoff/    內容檔與交接資料（specs/factory/<R-id>/ ＝ 各步驟文件）
dist/                  view.html、report.*（衍生檔，可重建）
backups/               每批次前的 db 備份（不進版控）
pm/tests/run_all.py    驗收測試（約 1–2 分鐘；畫面測試需要 node 與 playwright，沒有會略過）
```

## 開發者

- 跑測試：`python pm/tests/run_all.py`（在暫存副本上跑，不會動到 `project_A.db`）。
- 重建畫面：`python pm/skills/pm-view/scripts/build_view.py`。
- 設計準則：只用標準函式庫；所有寫入走 `ops.apply_batch`（整批原子、`batch_id` 冪等、`meta.rev` 只在有實際變更時 +1、每筆變更寫 `events`）；`pm-handoff/scripts/` 自成一體，可原樣貼到 Claude Code。
