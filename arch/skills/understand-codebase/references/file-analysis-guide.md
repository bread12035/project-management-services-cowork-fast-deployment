# 怎麼寫每個檔案的描述

目標：新人讀了你的描述，30 秒內知道「這個檔案幹嘛的、要不要讀、從哪裡讀」。

## 一、先讀對的東西
1. `batch-N.json`：符號清單、誰 import 它、它 import 誰、入口線索。
2. 原始碼：用 Read 讀。重點看：模組 docstring、類別與函式的名稱和開頭、`if __name__ == "__main__"`、讀寫外部資源的地方（檔案、資料庫、網路、subprocess）。
3. 不要只憑檔名猜。`utils.py` 常常不是工具箱。

## 二、summary：這個檔案做什麼
公式：**它是什麼 + 它負責什麼 + （必要時）為什麼存在**。1–2 句。

| 不好 | 好 |
|---|---|
| 這是一個處理資料的檔案。 | 把使用者貼上的 JSON 變更套用到資料庫。整批成功或整批取消，重複貼上會被忽略。 |
| 包含多個函式和類別。 | 定義三種任務狀態的轉換規則，並檢查任務之間不能形成循環。 |
| 工具函式。 | 提供日期（排除假日的工作天計算）和路徑的共用小工具，約 10 個檔案會用到。 |

規則：
- 用動詞開頭或「它是…」開頭。不要寫「這個檔案」「該模組」。
- 寫「做什麼」，不要複誦函式名稱。
- 看得出和外部世界的接觸就寫出來（讀哪個資料庫、呼叫哪個服務、跑哪個指令）。
- 不確定就寫「看起來是…（未確認）」，並放進 `watchOut`。

## 三、howToRead：怎麼切入與理解
- **startAt**：具體的第一站。
  - 好：`從 main()（第 210 行）開始，它按順序呼叫四個步驟`
  - 好：`先看 class Planner 的 __init__，了解它需要哪些設定；再看 plan()`
  - 好：`不用讀（只有 re-export）`
  - 不好：`從頭開始看`
- **readBefore**：讀懂這個檔案前，先讀哪 1–3 個內部檔案。優先選這個檔案常 import 且 `level` 較低的。沒有就留空。
- **keyPoints**：讀完要懂的 2–5 件事。寫成「能回答的問題」或「規則」。例：`重複送出同一個 batch_id 會發生什麼`。
- **watchOut**：容易誤會的地方：名字和行為不一致、隱藏的副作用、靠 `sys.path` 才 import 得到、很久沒用的程式碼、含疑似機密。

## 四、role、layer、complexity
**role**（這個檔案本身的性質）：`entry`、`core`、`data`、`util`、`config`、`test`、`glue`、`script`。
**layer**（它在架構裡的位置，每個專案自己定，3–7 層）。常見的切法，由左到右：
1. `entry`：CLI、啟動點、API 路由
2. `core`：主要邏輯、流程編排
3. `data`：資料庫、模型、檔案讀寫、外部服務存取
4. `util`：被很多檔案共用的小工具與設定
5. `test`：測試（放最後）

判斷提示：`entryHints` 有 `main-guard`／`cli`／`http-route` → 多半是 entry；`ioHints` 有 `db` → 多半是 data；`level` 0 且 `fanIn` 高 → 多半是 util 或 config。這些只是提示，要看程式碼。
**complexity**：`simple`（短、少分支）、`moderate`、`complex`（長、分支多、或狀態難懂）。可參考 `complexityHint`。

## 五、特殊檔案
- **空的或只有 re-export 的 `__init__.py`**：role `glue`，summary 一句話，startAt 寫「不用讀」。
- **語法錯誤（`parseError`）**：summary 寫「無法解析（語法錯誤）」並說明可能原因（例如 Python 2 語法）。
- **測試檔**：role `test`，summary 說它測哪個模組、測什麼行為。layer 放 `test`。
- **很大的檔案（>800 行）**：不要逐行讀。看符號清單，挑 `main` 與最常被呼叫的函式讀，summary 寫整體責任。
- **自動產生的檔案**：summary 註明是產生的，complexity `simple`，startAt 寫「不用讀，看產生它的來源」。

## 六、global.json：怎麼寫
- `project.description`：它是什麼、給誰、解決什麼問題。
- `project.howToStart`：給新人的 3–5 步。例：`1) 先看 README 的流程圖 2) 讀 cli.py 的 main() 3) 跟著它進 ops.py 4) 其餘 ops_*.py 用到再看`。
- `layers`：見上方「layer」。`description` 寫這一層的責任。
- `tour`：先看 `overview.json` 的 `entryCandidates` 和 `levels`。
  - 有入口：入口 → 它直接 import 的核心 → 再往下。
  - 沒有入口（函式庫）：`level` 0 的基礎檔 → 往上。
  - 每步的 `description` 說「為什麼這一步在這裡」，不是只列檔名。
  - 遇到循環依賴（`cycles`）：把循環裡的檔案放在同一步，並在描述中指出。

## 七、寫完前自查
- 每個 `layer` 都在 global 定義過嗎？
- 每個 `readBefore` 和 `tour` 的路徑都真的存在嗎？
- 有沒有把程式碼、密碼、token 抄進描述？
- 有沒有「不確定卻寫得很確定」的地方？
