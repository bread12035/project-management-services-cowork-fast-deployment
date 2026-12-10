# notify-api: notification API spec (sample data)

Status: approved (active)  Related tasks: T-104, T-105  Related feature: F1-1 Email channel

## Purpose
When an order changes state, the notification service delivers a message to the channel the user chose (Email, Slack).

## Interface
- `POST /notifications`: create one notification (body: `order_id`, `channel`, `template`, `recipient`)
- Returns `notification_id` (UUID); all retries and de-duplication use it
- `GET /notifications/{id}`: read the status (`queued` | `sent` | `failed`)

## Channels
- Email: sent through the company SMTP relay
- Slack: forwarded through the Slack gateway; each channel is rate-limited on its own

## Acceptance criteria
- About 50,000 notifications per day, peak on the hour; the worker scales horizontally
- After sending, the status changes from `queued` to `sent`; a failed send is recorded as `failed` and handed to retry (see REQ-1)
