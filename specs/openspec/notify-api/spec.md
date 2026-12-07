# notify-api：通知 API 規格（範例資料）

狀態：已核准（active）　關聯任務：T-104、T-105　關聯需求：F1-1 Email 管道

## 目的
訂單狀態改變時，由通知服務把訊息送到使用者指定的管道（Email、Slack）。

## 介面
- `POST /notifications`：建立一則通知（body：`order_id`、`channel`、`template`、`recipient`）
- 回傳 `notification_id`（UUID），之後的重試與去重都以它為準
- `GET /notifications/{id}`：查詢狀態（`queued`｜`sent`｜`failed`）

## 管道
- Email：經公司 SMTP Relay 寄出
- Slack：經 Slack Gateway 轉發；每個頻道各自限流

## 驗收條件
- 單日約 5 萬則，尖峰在整點，Worker 可水平擴充
- 送出後狀態會從 `queued` 變 `sent`；寄不出去記為 `failed` 並交給重試（見 notify-retry）
