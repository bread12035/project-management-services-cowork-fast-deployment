# refactor-notify：拆分舊的 NotifyManager（範例資料）

狀態：草稿（draft）　關聯任務：T-107

## 問題
`NotifyManager` 同時處理 Email、Slack、重試與格式化，改一個管道就會動到其他管道。

## 做法（深模組）
對外只留 `send()`；把各管道細節藏在 `Sender` 介面後面，之後換管道不影響呼叫端。

## 步驟（展開草案見 expand-draft.json，核准前不進資料庫）
1. 補特徵測試，鎖住現有行為
2. 抽出 `Sender` 介面
3. 把 Email、Slack 實作搬進去
4. 移除舊的 `NotifyManager`
