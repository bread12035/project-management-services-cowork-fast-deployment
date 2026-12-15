---
name: "set-acceptance-criteria"
description: "在 grillme 之後、system design 之前，依 Goal、Context、Constraints 建立功能面與系統面的驗收標準 feature-list（最多 20 條），並逐條與使用者確認。"
---

# set-acceptance-criteria

把需求變成一份可檢查的驗收標準清單（feature-list）。每一條標準都能回答 pass 或 fail。

## 定位

流程順序：grillme → set-acceptance-criteria → system design → 開發 → evaluator 驗證。

- 需求已在 grillme 問清楚。這個 skill 不重做需求訪談。
- 系統設計在後面。這個 skill 不選技術、不畫架構、不拆模組、不寫 code。
- 標準寫「結果要怎樣」，不寫「怎麼做」。

## 輸入

三樣。使用者可以貼文字，也可以指向檔案（例如 grillme 的產出）。

- Goal：要做出什麼。
- Context：資料、環境、使用者、規模。
- Constraints：不能做什麼、品質門檻、時間、成本、合規。

## 輸出

`docs/feature_list.json`，沒有 docs 資料夾就建立。兩個部分合計最多 20 條。

已有同名檔案時，先問使用者要不要覆蓋，不要直接蓋掉。

格式範例：

```json
[
  {
    "id": "F01",
    "category": "feature",
    "description": "輸出表含下月預測值與 80% 區間",
    "steps": [
      "執行 python forecast.py --month 2027-01",
      "讀取 output/forecast.csv",
      "確認欄位 pred、low80、high80 存在且沒有空值"
    ],
    "checker": "code",
    "from": ["Goal"],
    "passes": false
  },
  {
    "id": "F02",
    "category": "feature",
    "description": "報告說明預測用了哪些資料來源",
    "steps": ["讀取 output/report.md"],
    "checker": "llm_rubric",
    "rubric": {
      "pass": "每個資料來源都有名稱與起訖日期",
      "fail": "任何一個來源缺少名稱或起訖日期",
      "unknown": "報告引用附件，但附件內容沒有提供"
    },
    "from": ["Goal", "Constraints"],
    "passes": false
  },
  {
    "id": "S01",
    "category": "system",
    "description": "同一筆事件重送兩次，只產生一筆結果",
    "steps": [
      "送出同一個事件 ID 兩次",
      "查詢結果表",
      "確認該事件 ID 只有一列"
    ],
    "checker": "code",
    "from": ["Context"],
    "passes": false
  }
]
```

欄位：

- `id`：功能面用 F01、F02…；系統面用 S01、S02…。
- `category`：`feature` 或 `system`。
- `description`：一句話。一個行為，一個結果。
- `steps`：檢查步驟，含輸入與預期輸出。檢查者要看的東西（檔名、欄位、指令、門檻數字）全部寫在這裡。
- `checker`：誰來檢查。`code`、`llm_rubric`、`human` 三選一。
- `rubric`：只有 `llm_rubric` 需要。分 pass、fail、unknown 三種判定。
- `from`：這一條來自 Goal、Context、Constraints 的哪一項。
- `passes`：一律從 `false` 開始。

## 寫標準的規則

1. 一條只寫一個行為。
2. 兩位專家看同一份結果，會得到同一個 pass 或 fail。
3. 門檻用數字或明確條件。不寫「很快」「好用」「準確」。
4. 寫結果，不寫路徑。不規定要用哪個技術或哪個步驟。
5. Constraints 裡有禁止事項時，至少寫一條「不該發生」的標準。

## checker 怎麼選

- `code`：程式能判斷的，一律用 code。例如 test、指令輸出、資料庫狀態、欄位檢查。
- `llm_rubric`：要判斷意思或品質時才用。一個維度一條 rubric。一定要有 unknown 的判定。
- `human`：程式和 LLM 都不適合時才用。例如視覺感受、主觀偏好。

## 流程

### Step 0：檢查輸入，必要時反問

1. 讀入 Goal、Context、Constraints。
2. 只在「寫不出 pass 或 fail」時才反問。例如：缺數字門檻、缺環境說明、輸入格式不明、Goal 與 Constraints 互相衝突。
3. 用 AskUserQuestion 問。一次最多 3 題。能給選項就給選項。沒有這個工具就用文字問。
4. 不重做需求訪談。需求層的問題屬於 grillme。
5. 使用者說「你決定」時，選一個合理預設，並記下這個假設。逐條確認時一併顯示。

### Step 1：Part A，功能面標準

參考 Goal、Context、Constraints。寫「使用者或呼叫者看得到的行為」：

- 主要流程：給什麼輸入，得到什麼輸出。
- 重要的邊界輸入，例如空值、過大、格式錯誤。
- Constraints 裡禁止的行為。

Context 用來判斷：誰是使用者、輸入長什麼樣、資料有多大。

### Step 2：Part B，系統面標準

主要參考 Context、Constraints。Goal 只用來確認範圍。寫「系統必須做到的性質」，而且是可觀測的：

- 效能與規模的門檻。
- 安全與權限。
- 資料正確、不重複。
- 失敗與重試時的行為。
- 環境與部署限制，例如內網不能連外網。
- 可觀測性，例如哪些事件要留 log。

只寫性質，不寫實作。

### Step 3：檢查總數

1. Part A 加 Part B 合計不超過 20 條。
2. 超過時，先合併相近的條目，再刪優先度低的。優先度由高到低：直接對應 Goal、Constraints 的硬限制、其他。
3. 開始逐條確認前，列出被刪或被合併的條目，讓使用者可以換回。

### Step 4：逐條確認

一次只問一條。每一條顯示：id、category、description、steps、checker（`llm_rubric` 加 rubric）、from，有假設時也顯示假設。

用 AskUserQuestion 問，選項：認可、修改、刪除。

- 認可：進下一條。
- 修改：問使用者要改 description、steps、checker 的哪一項。改完後重新顯示同一條，再問一次。
- 刪除：從清單移除，不自動補新條。使用者要補時，新增一條，走同樣的確認。

全部條目都認可之前，不寫檔。

### Step 5：寫檔與收尾

1. 把認可的條目寫入 `docs/feature_list.json`。所有 `passes` 都是 `false`。
2. 回報：總共幾條，功能面幾條，系統面幾條，各 checker 幾條。
3. 提醒一句：後續 coding agent 只能改 `passes`，不能刪除或修改條目。
4. 下一步是 system design。

## 不做的事

- 不做需求訪談（grillme 的工作）。
- 不做系統設計、不選技術（system design 的工作）。
- 不寫 code。
- 使用者還沒認可的條目，不寫入檔案。