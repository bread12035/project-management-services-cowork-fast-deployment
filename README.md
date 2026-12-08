# 專案管理系統 × Cowork（PoC，附範例資料）

把這個資料夾當作 **Cowork 的 working folder**，用對話管理專案：任務、時程、需求 DAG、SDD 訪談、架構評估、Dreaming、交接。
資料全在 `project_A.db`（SQLite），畫面是唯讀的 `dist/view.html`；畫面上的修改先放進「指令籃」，複製後貼給 Claude 套用。

> 內建**範例資料**（專案「訂單通知服務」：10 個任務、需求 DAG、SDD session、架構圖、Dreaming 筆記與待審項目）。想重來：`python pm/skills/pm-db/scripts/init_db.py --sample --force`。範例資料的日期以 2026-12-07 為「今天」；之後打開想看到一模一樣的風險與數字，執行前設環境變數 `PM_TODAY=2026-12-07`。

## 開始

1. 把這個 repo 設成 Cowork 的 working folder（或 `git clone` 之後選那個資料夾）。
2. 第一句話：**「請先讀 PM_AGENT.md」**。Claude 會依你說的話找對應的 skill。
3. 只需要 Python 3（標準函式庫，不用安裝任何套件）。

## 實際操作看看（約 15 分鐘）

| 你說 / 你做 | 會發生什麼 |
|---|---|
| 「列出任務」「T-106 的細節」 | `crud.py list`／`show`（唯讀） |
| 「T-105 延後 3 天」 | 先解析、`--dry-run` 預覽，再套用。T-105 結束日 12/17 → 12/22，**T-108／T-109／T-110 連動順延**，T-106／T-107 不動 |
| 「更新畫面」→ 開 `dist/view.html` | 九頁：看板、時程、需求 DAG、SDD Session、需求與設計、系統架構、Dreaming、交接、報告（暖紙 Ivory 三欄版面，左右欄可收合、有專注模式） |
| 在畫面上改幾件事 → 右下「指令籃」→ 複製給 Cowork → 貼上 | 同一任務多次修改會合併；資料庫被改過的項目會被**跳過並回報衝突**；同一份再貼一次是 `already_applied` |
| 「更新報告」 | 完成度 36%、2 個風險（T-103 等核准 2 天；T-104／T-105 同時改同一份規格） |
| 「同步 infra」 | 讀 `arch/reference/infra-catalog-next.json`（SMTP v2.1、Vault v6）→ 看差異 → 套用 → 受影響的評估標「過期」→ 重新評估 |
| 「繼續 grill」 | `sdd-2026-12-07-a` 還有 6 個問題沒答；回答後記成「已決定」，採用子需求提案，結束時寫進 DAG（自動 commit） |
| 「DAG 關鍵路徑」「還原到 v0.2」 | 關鍵路徑 F2-1 → F1-3 → F4（權重 16）；還原＝新增一個 commit，不改寫歷史 |
| 「核准 review」 | 有衝突的項目必須指定 `keep_new`／`keep_old`／`merged_manually` |
| 「交接 T-105 給 Code」 | 產生 handoff/2 封包（單一程式碼框）。貼到 Claude Code 後它會驗證、套用、做完回傳回條，你再貼回來 |

### 交接（Cowork ↔ Claude Code）怎麼試

```bash
python pm/skills/pm-crud/scripts/crud.py export-items --to code --task T-105 --kinds spec,dag,tasks,decisions --out /tmp/items.json
python pm/skills/pm-handoff/scripts/handoff.py commit --items /tmp/items.json --to code --message "T-105 交接"
python pm/skills/pm-handoff/scripts/handoff.py bundle      # 輸出可整段貼到 Claude Code 的腳本與說明
```
封包只是文字：兩邊不需要共用檔案系統。封包有 `body_hash`（竄改或貼漏會被擋）與 `stream.parent`（漏了前一個會被擋），收件端的規格若被改過會 `base_mismatch`，不會被覆蓋。

## 資料夾

```
PM_AGENT.md            入口：意圖 → skill、全域規則
project_A.db           資料庫（範例資料；只經 ops 寫入）
pm/lib/                核心：ops.py（唯一寫入口）、dagcore、各領域 ops_*.py
pm/skills/<11 個>/      SKILL.md + scripts + references
specs/  arch/  dreaming/  domain/  handoff/    內容檔與交接資料
dist/                  view.html、report.*（衍生檔，可重建）
backups/               每批次前的 db 備份（不進版控）
pm/tests/run_all.py    驗收測試（39 項，約 1 分鐘）
```

## 開發者

- 跑測試：`python pm/tests/run_all.py`（在暫存副本上跑，不會動到 `project_A.db`）。
- 重建畫面：`python pm/skills/pm-view/scripts/build_view.py`。
- 設計準則：只用標準函式庫；所有寫入走 `ops.apply_batch`（整批原子、`batch_id` 冪等、`meta.rev` 只在有實際變更時 +1、每筆變更寫 `events`）；`pm-handoff/scripts/` 自成一體，可原樣貼到 Claude Code。
