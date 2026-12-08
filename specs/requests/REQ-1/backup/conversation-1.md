# CONV-1: Planning chat, 2026-12-05 (excerpt)

Backup of a Conversation pasted into request REQ-1. Hash 98086366, added 2026-12-05 09:40:00.

---

You: What should happen when Slack is down for an hour?
Claude: Failed sends need to wait somewhere and be retried. The question is how many times, and where they wait.
You: Three tries is enough. I would rather keep our own table than depend on the MQ dead-letter queue right now.
Claude: Then every retry must be safe to repeat. Do you already have an id per notification?
You: Yes, notification_id from the create call.
