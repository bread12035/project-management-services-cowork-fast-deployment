# order-notify domain knowledge（v3，範例資料）

- 訂單與通知必須同一交易寫入，之後由 relay 發布（Outbox）。
- 每則通知帶 notification_id，重試以它去重，確保不會重複寄出。
- 送失敗最多重送 3 次，失敗進 retry 表，不依賴 MQ 的延遲訊息。
- Email 走公司 SMTP Relay，Slack 走 Slack Gateway，兩者各自限流。
- 單日約 5 萬則，尖峰在整點，Worker 要能水平擴充。
