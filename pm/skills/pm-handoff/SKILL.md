---
name: pm-handoff
description: 把需求變更以 handoff/2 封包交接給 Claude Code 或同事，或驗證並套用收到的封包與回條。說「交接」「commit」「push 給 code」或貼上封包時使用。
---

# pm-handoff：交接

用 **handoff/2 封包**（類似 git commit：stream、parent、`body_hash`）在 Cowork、Claude Code 與同事之間傳規格、DAG、決策。傳的是**文字**：整段貼過去即可，不需要共用檔案系統。

## 送出（Cowork → Code／同事）
1. 先選要交什麼（畫面「交接」頁，或使用者口述）：`crud.py export-items --to code --task T-105 --kinds spec,dag,tasks,decisions --out /tmp/items.json`。
2. `python pm/skills/pm-handoff/scripts/handoff.py commit --items /tmp/items.json --to code --message "…"`。
3. 把輸出整段（含 `-----BEGIN HANDOFF-----` / `-----END HANDOFF-----`）放在**單一程式碼框**給使用者；用 `task.set` 把任務的 `handoff_to`／`handoff_state=pending` 寫回資料庫。
4. 前一個封包還沒被確認（`ahead` > 0）時，預設拒絕；使用者確定要連續送才加 `--stack`。

## 收到（回條）
`handoff.py apply` 驗證通過才寫入並記 log；回條會更新 `acked`，並輸出**建議套用的 pm-changes**（進度、狀態）與規格／DAG 變更請求。**建議不會自動套用**，給使用者看過再走 pm-crud。驗證失敗（`bad_body_hash`、`missing_parent`、`base_mismatch`…）要原樣告訴使用者，不要硬套。

## 指令
`status`、`commit`、`show`、`verify`、`apply`、`make-report`、`head`、`log`、`bundle`（輸出可貼到 Claude Code 的套件文字）。

## 規則
- `pm-handoff/scripts/` **必須自成一體**：`hash.py`、`handoff.py` 不得 import `pm/lib`、不得讀 .db，因為要原樣貼到 Claude Code 環境。
- scope 預設 `internal`；要給外部用 `--scope external-safe`，先確認內容沒有內部資訊。
- 封包格式與錯誤碼見 `references/packet-spec.md`；Claude Code 那一側的做法見 `references/code-side-guide.md`。
