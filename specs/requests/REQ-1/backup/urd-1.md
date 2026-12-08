# URD-1: Order Notification Service URD v0.3 (excerpt)

Backup of a URD pasted into request REQ-1. Hash f849345b, added 2026-12-05 09:40:00.

---

Order Notification Service - URD v0.3 (excerpt)

R1. When an order changes state, the user must receive a notification on the channel they chose (Email or Slack).
R2. A failed delivery must be retried automatically, and the user must never receive the same notification twice.
R3. Operations must be told when a notification still fails after all retries.
R4. About 50,000 notifications per day, with a peak on the hour.
