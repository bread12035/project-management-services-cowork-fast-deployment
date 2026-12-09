# handoff/3 packet

```json
{
  "protocol": "handoff/3", "id": "HO-0007", "type": "push|sync|report",
  "from": "cowork", "to": "code", "created_at": "2026-12-07T18:00:00+08:00", "scope": "internal",
  "stream": {"name": "order-notify", "seq": 3, "parent": "ab12cd34"},
  "message": "...",
  "items": [{"kind": "spec", "id": "notify-api", "hash": {"base": "1a2b3c4d", "new": "5e6f7a8b"}, "content": "..."}],
  "report_requested": ["test results", "deviations from the spec"],
  "body_hash": "e9d8c7b6"
}
```

- Item kinds: `spec`, `features` (a Feature Map slice: features + dependencies), `tasks`, `decisions`, `acceptance`, `review` (findings of a doc review), `notes`, `arch`, `infra_ref`. Versioned kinds (`spec`, `features`, `arch`, `infra_ref`, `review`) carry `hash.base` / `hash.new`.
- `body_hash`: the packet without `body_hash`, serialised with `sort_keys`, compact separators and UTF-8; first 8 hex digits of its SHA-256. It is also the **commit id**.
- `stream.parent`: the commit id of the "previous packet" the sender remembers (null for the first; `type=sync` realigns). The receiver's head must equal the parent for the packet to be accepted (fast-forward).
- `items[].hash`: `base` is what the sender believes the receiver has now, `new` is the new content. If the receiver's local hash differs from `base`, that is `base_mismatch` (the other side changed it) and the whole packet is refused.
- Report (`type=report`): `reply_to`, `accepted` (the accepted commit), `status` (applied|partial|blocked), `progress[]` (task, pct, status), `deviations[]`, `spec_change_requests[]`, `feature_change_requests[]`, `notes`.

## Verification results (`code`)
| code | Meaning |
|---|---|
| `ok` / `already_applied` | Passed / already received (idempotent) |
| `bad_protocol`, `wrong_recipient` | Not handoff/3, or the recipient is not me |
| `bad_body_hash` | The content was changed or cut off (common: a part was missed when pasting) |
| `missing_parent` | The previous packet has not arrived yet (`need_from` is my current head): ask the sender to paste it first |
| `base_mismatch` | My local spec differs from the version the sender expects: align first, then receive |
| `hash_new_mismatch` | The content does not match the claimed new hash |
