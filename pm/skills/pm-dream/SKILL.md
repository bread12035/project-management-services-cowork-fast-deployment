---
name: pm-dream
description: 執行 Dreaming：抽取筆記、整理 wiki、review、濃縮 domain knowledge。說「執行 Dreaming」「核准 review」時使用。
---

# pm-dream：Dreaming

把專案的對話與紀錄定期整理成：**筆記 → wiki（經 review）→ domain knowledge**。

## 流程
- **Dreaming 1：抽取筆記**（預設每天 02:00）：`dream.py run-start D1` → 讀上次 run 之後的新來源，抽出決策、領域概念、踩過的坑；每則筆記一個檔 `dreaming/notes/YYYY-MM-DD-<slug>.md`，`note-add` 登記 → `run-finish`。
- **Dreaming 2：整理 wiki**（預設每週日 03:00）：讀 `pending` 筆記，按主題分組，對每個目標頁決定 new／update，把**提案檔**寫到 `dreaming/review/`，`review-add` 登記（信心、來源筆記、是否衝突）。**絕不直接改 `wiki/`。**
- **Review**：使用者核准（畫面或「核准 review 3」）→ `approve ID`：提案複製到 `wiki/`、版本 +1、來源筆記標 merged。有衝突的必須指定 `--resolution keep_new|keep_old|merged_manually`。
- **Domain knowledge**：`compile-domain NAME` 彙整已核准頁面 → 你濃縮成 `domain/<name>.md` 草稿 → `draft-domain` → 使用者 `approve-domain`。其他 session 開始時讀最新 approved 版。

## 指令
```
python pm/skills/pm-dream/scripts/dream.py status | sync | schedule-info
python pm/skills/pm-dream/scripts/dream.py run-start D1|D2     run-finish ID --status success|failed [--stats JSON]
python pm/skills/pm-dream/scripts/dream.py note-add FILE --source-kind chat|folder|sdd|task|manual [--source-ref R] [--counts JSON]
python pm/skills/pm-dream/scripts/dream.py review-add --page wiki/x.md --kind new|update --proposed FILE --confidence high|mid|low [--conflict] --notes 1,2
python pm/skills/pm-dream/scripts/dream.py approve ID [--resolution …]     reject ID [--reason …]
python pm/skills/pm-dream/scripts/dream.py compile-domain NAME     draft-domain NAME --path domain/x.md     approve-domain ID
```

## 規則
- 不收私人或與專案無關的內容。
- 失敗要寫 `failed` 與原因，不自動重跑。
- 沒有排程功能時，使用者說「執行 Dreaming 1」就手動跑。
- 來源順序、筆記與 wiki 範本見 `references/`。
