# handoff/2 封包

```json
{
  "protocol": "handoff/2", "id": "HO-0007", "type": "push|sync|report",
  "from": "cowork", "to": "code", "created_at": "2026-12-07T18:00:00+08:00", "scope": "internal",
  "stream": {"name": "order-notify", "seq": 3, "parent": "ab12cd34"},
  "message": "…",
  "items": [{"kind": "spec", "id": "notify-retry", "hash": {"base": "1a2b3c4d", "new": "5e6f7a8b"}, "content": "…"}],
  "report_requested": ["測試結果", "偏離規格之處"],
  "body_hash": "e9d8c7b6"
}
```

- `body_hash`：封包去掉 `body_hash` 後，以 `sort_keys`、緊湊分隔符、UTF-8 序列化，SHA-256 前 8 碼。它同時是 **commit id**。
- `stream.parent`：寄件端記得的「上一個封包」的 commit id（第一個為 null；`type=sync` 重新對齊）。收件端的 head 必須等於 parent 才收（fast-forward）。
- `items[].hash`：`base` 是寄件端認為對方現在的內容，`new` 是新內容。收件端本地內容 hash 與 `base` 不同＝`base_mismatch`（對方改過），整包拒收。
- 回條（`type=report`）：`reply_to`、`accepted`（被接受的 commit）、`status`（applied|partial|blocked）、`progress[]`（task、pct、status）、`deviations[]`、`spec_change_requests[]`、`dag_change_requests[]`、`notes`。

## 驗證結果（`code`）
| code | 意義 |
|---|---|
| `ok` / `already_applied` | 通過／已收過（冪等） |
| `bad_protocol`、`wrong_recipient` | 不是 handoff/2、收件人不是我 |
| `bad_body_hash` | 內容被改過或被截斷（常見：貼的時候少貼一段） |
| `missing_parent` | 前一個封包還沒收到（`need_from` 是我目前的 head）→ 請對方補貼 |
| `base_mismatch` | 本地的規格與對方預期的版本不同 → 先對齊再收 |
| `hash_new_mismatch` | 內容與宣稱的新 hash 不符 |
