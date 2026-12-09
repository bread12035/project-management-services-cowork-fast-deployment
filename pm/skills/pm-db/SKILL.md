---
name: pm-db
description: 建立或升級專案管理資料庫 coding_factory.db（舊範例 project_A.db）、載入起始資料。要初始化、重建、遷移資料庫時使用。
---

# pm-db：資料庫

`coding_factory.db`（`pm/config.json` 的 `db`）是唯一真實來源（SQLite，無 WAL）。其他檔案（`plan.md`、畫面、報告）都是由它產生的衍生物。舊的範例資料「訂單通知服務」還在 `project_A.db`，把 `db` 改回去就能看。

> 通則：**所有寫入都走 `ops.apply_batch`**（腳本只是單一 op 的包裝）。不要直接對資料庫下 INSERT／UPDATE／DELETE。

## 什麼時候用
- 第一次建立 Coding Factory：`python pm/skills/pm-db/scripts/init_db.py --factory`（專案名稱、Dreaming 兩條排程、第一個需求 R-1，8 個步驟都尚未完成；rev 維持 0）。
- 舊範例資料：`--sample`（只能用在剛建立、rev=0 的空庫；與 `--factory` 擇一）。
- 想砍掉重練：`--force`（會先備份到 `backups/`）。
- 版本升級、只補缺的表／索引／trigger：`--migrate`（不動既有資料；v2 的庫會多出 `cf_*` 六張表）。

## 規則
- 已存在的 db，沒有 `--force` 不覆蓋。
- 允許不經 ops 寫入的只有：`init_db.py`（`--factory` 直接呼叫 `ops_factory.req_add`，不動 rev）、`pm/lib/sample.py`、測試。其他一律走 `crud.py apply-batch`。
- `.db` 不要放在 OneDrive／Dropbox 這類同步資料夾（同步程式可能在寫入中途複製檔案）。
- 每次套用批次前，`common.backup_db()` 會備份，保留最近 `backup_keep`（預設 10）份。
- `meta.rev` 只在批次真的改了東西時 +1；`meta.schema_version` 標示 schema 版本（目前 3）。

## 細節
欄位、狀態機與規則見 `references/schema.md`；SQL 在 `assets/schema.sql`。
