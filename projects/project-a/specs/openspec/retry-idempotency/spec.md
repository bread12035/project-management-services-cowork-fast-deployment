# Retry and idempotency

## Requirements
- A failed send is retried up to 3 times.
- Retries de-duplicate on `notification_id`, so a retry never produces a second message.
- After the 3rd failure the notification is marked `failed`.

## Design
- Failed sends are written to our own retry table; the internal MQ dead-letter queue is not used for now.
- The notify worker reads due rows from the retry table and calls the channel sender; `notification_id` is the idempotency key.
- The retry table keeps one row per notification and channel, with `attempts` and `next_attempt_at`.

## Acceptance criteria
- The 3rd failure marks the notification `failed`
- Retrying the same `notification_id` never produces a second message
