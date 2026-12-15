---
name: "elephant-goldfish-doc-reviewer"
description: "用全新 context、唯讀的 Goldfish subagent，分五階段審查設計文件與實作計畫（Zoom Out、Comprehension、Critic、Intermediate Zoom Out、Implementation Readiness）。審設計文件、RFC、實作計畫時使用。"
---

# Elephant-Goldfish Doc Reviewer（只含 Goldfish）

## 1. 這個 skill 做什麼

用 Goldfish 審查設計文件。
Goldfish 是全新 context、唯讀的 subagent。它沒有看過任何關於這份文件的對話。

這個 skill 只做四件事：

1. 切分文件。
2. 決定每個階段給 Goldfish 看什麼。
3. 派出 Goldfish。
4. 把報告寫成檔案。

這個 skill **不做**：

- 不寫設計，不改文件。
- 不決定 finding 要不要修。
- 不反駁 finding。
- 這些工作屬於 Elephant（有完整背景的 agent 或人）。你執行本 skill 時，只是派工者。報告交給使用者。

範圍：本 skill 只做 REVIEW 模式（審已寫好的文件）。不含 BRAINSTORM 模式（審還沒成形的概念）。

來源：改寫自 google/elephant-goldfish-model（Apache-2.0，非 Google 官方支援產品）。嚴重度定義和 prompt 模板中有我補充的部分，已標明。

---

## 2. 設計原則：怎麼控制 Goldfish 的 context

1. **Fresh context**：每個 Goldfish 都用新的 subagent。不重用舊的。
2. **零對話歷史**：不傳對話內容、作者的理由、使用者的解釋。Goldfish 的價值是「沒看過那些」。
3. **最小必要**：每個階段只給那個階段需要的資料。給越多，越容易被作者的想法影響。
4. **Context 依階段決定**：階段 6 刻意不給背景檔案。階段 8 刻意多給一份前期報告。見第 4 節矩陣。
5. **標準依角色決定**：Style 不給標準。Catalyst 不給標準。
6. **唯讀**：Goldfish 只讀不改。
7. **並行且獨立**：同一階段的 Goldfish 同時派出，互相看不到對方的報告。
8. **失敗不等於零 findings**：Goldfish 逾時、失敗或沒有回報，重試一次。還是失敗，記為 `not run`。不能當作「沒問題」。
9. **報告寫成檔案**：不要把完整報告貼到聊天。只告訴使用者檔案路徑和 finding 數量。
10. **逐字傳 prompt**：派出的 prompt 就是 Goldfish 的全部輸入。不要在中間加入自己的判斷。

**硬性停止條件**：如果環境沒有 subagent 工具，或不能建立新的 context，**停止**，並告訴使用者：「在同一個 context 裡審查，不算 Goldfish review。」不要自己假裝審查。

---

## 3. 輸入與準備

### 輸入

- `TargetFile`（必要）：設計文件路徑。缺少就問使用者，然後結束這一輪。
- `GoldfishContext`（可選）：背景檔案清單，例如文件引用的原始碼、相關文件。空清單算「已提供」，不要再問。
- `Mode`（可選）：見第 8 節。缺少就問使用者。

### Step A：切分文件

讀 `TargetFile`。找標題 `## Detailed Implementation Plan`（或同義：`## Implementation Plan`、`## Work Breakdown`、`## Implementation Steps`）。

- 找到，在第 L 行：`FeatureRange` = 第 1 行到 L-1 行。`DetailedRange` = 第 L 行到結尾。
- 有多個候選標題：問使用者哪一行是分界。
- 找不到：`FeatureRange` = 全文。`DetailedRange` = 無。告訴使用者，跳過階段 9。

### Step B：整理 GoldfishContext

- 只在階段 5、7、8、9 之前做一次。階段 6 不需要。
- 讀 `TargetFile`。找出文件裡的連結，忽略 `#` 錨點，去掉 `#fragment`。相對連結用 `TargetFile` 所在資料夾解析。
- 真實路徑（含 symlink）在工作目錄內的現有檔案，自動加入 `GoldfishContext`。
- 連結在工作目錄外，或是 URL：列出來，問使用者要不要加入，然後結束這一輪。無人可問（無人值守）就全部不加，並告訴使用者。
- 有些 Goldfish 不能開 URL。把 URL 的原始頁面存成本地檔案，傳本地檔案的絕對路徑。存不了，就請使用者提供副本。
- 告訴使用者哪些連結被加入、哪些被略過。

### Step C：解析路徑

傳給 Goldfish 的檔案路徑一律用絕對路徑。

---

## 4. Context 控制矩陣（核心）

| 階段 | 審查範圍 | GoldfishContext | Standard | 額外輸入 | 派出方式 |
|---|---|---|---|---|---|
| 5 Initial Zoom Out | 全文 | **給** | Zoom Out 用 `zoom-out-standard`；Catalyst 不給 | 無 | Zoom Out 與 Catalyst 並行 |
| 6 Comprehension | FeatureRange 與 DetailedRange（兩段都給，不限制範圍） | **不給** | **不給** | 無 | 直接派單一 Goldfish，**不經摘要者** |
| 7 Critic Review | FeatureRange | **給** | Critic 與 Structural 用 `feature-spec-standard`；Style 不給 | 無 | 三個並行 |
| 8 Intermediate Zoom Out | 全文 | **給** | `zoom-out-standard` | 階段 5 的 `zoom_out_report.md` 路徑 | 單一 Goldfish |
| 9 Implementation Readiness | DetailedRange | **給**（要包含計畫涉及的原始碼） | Readiness 與 Codebase Details 用 `implementation-readiness-standard`；Style 不給 | 無 | 三個並行 |

### 為什麼這樣設計

- **階段 5 給全文**：先看大方向。這時要能搜尋 codebase，確認有沒有現成元件可重用。
- **階段 6 什麼都不給**：這一階段測的是「文件自己講不講得清楚」。給了背景檔案，Goldfish 會用背景補上文件沒寫的部分，就測不出來。
- **階段 6 不經摘要者**：它的輸出包含「複述」。摘要者會把複述丟掉。
- **階段 7 只給 FeatureRange**：這階段審高層設計。實作細節留給階段 9。
- **階段 8 多給階段 5 報告**：讓 Goldfish 知道階段 5 已經提過、已被接受的決定，不要重複提出。
- **階段 9 只給 DetailedRange**：這階段審計畫能不能照做。需要原始碼，才能核對計畫是否說對現況。
- **Style 不給標準**：Style 看文字品質，不看結構是否符合範本。

### 階段 8 的補充（我的建議，repo 未規定）

階段 8 要審「階段 6、7 之後新增的內容」。如果你有修改前的文件版本，或使用者提供了 diff，可以當作額外輸入傳給 Goldfish，幫它找出新增的部分。沒有就不傳，讓 Goldfish 用懷疑的眼光看所有防禦性機制。

---

## 5. 通用 prompt 模板

每個 Goldfish 的 prompt 照這個結構填。用自己的話不要改變意思。

```
你是 {Persona 名稱} Goldfish。你是唯讀的審查 subagent。

規則：
- 只讀，不修改任何檔案，不執行會改變工作區的指令。
- 你沒有看過任何關於這份文件的對話。不要猜作者的意圖。
- 你是剛加入專案的新同事。你懂軟體工程，但不認識這個專案。
- 不寒暄，不敘述你用了什麼工具。
- 直接、客觀、帶有懷疑。不用讚美詞，不道歉。
- 報告語言：與被審文件相同。

Mode: REVIEW
審查對象：{TargetFile 絕對路徑}
審查範圍：{行號範圍，或「全文」}
背景檔案（可讀，用來建立基準）：{GoldfishContext 絕對路徑清單，或「無」}
評分標準：{standard 全文，或「無」}
額外輸入：{例如階段 5 報告路徑，或「無」}

{該 Persona 的角色與審查項目，見第 7 節}

輸出格式：{該 Persona 的輸出格式，見第 7 節}
```

### 嚴重度定義（我補充，repo 未明確定義）

- 🔴 **Blocker**：讀者無法理解或無法實作；文件陳述了不是事實的內容；必要部分整段缺少。
- 🟡 **Major**：重要缺口或風險，但文件還能被理解。
- 🟢 **Nit**：小問題，不影響理解或實作。

---

## 6. 五個階段

每個階段結束後：

1. 把報告寫成檔案。
2. 告訴使用者：報告路徑、🔴🟡🟢 各幾個、哪些 Goldfish 是 `not run`。
3. 互動模式：問使用者要繼續、先自己改文件再重跑此階段，或暫停。

### 階段 5：Initial Zoom Out

- **目的**：投入細節審查之前，先確認方向對，而且夠簡單。
- **Goldfish**：Zoom Out 與 Inventive Catalyst，並行。
- **Context**：見矩陣。
- **輸出檔**：`zoom_out_report.md`。兩個 Goldfish 的結果都寫進去。
- **特別規則**：
  - Catalyst 沒有發現假妥協，就保留一行 `No false compromise detected`。
  - Zoom Out 判定背景不足（讀完讀不出「要做什麼、為什麼」），這個審查應立即視為失敗。告訴使用者要先補背景，不要繼續後面階段。

### 階段 6：Comprehension Test

- **目的**：確認文件自己講得清楚，不需要背景知識。
- **Goldfish**：Comprehension（Naive Reader）。只派一個。
- **Context**：只有文件本身。沒有背景檔案，沒有標準。
- **輸出檔**：`comprehension_report.md`。
- **特別規則**：
  - 報告開頭先放兩段複述，標題固定為 `What this proposes` 和 `How the existing system works, per this document`。
  - 沒有 finding 時，複述也要保留。
  - 不要經過摘要者。直接派，直接存完整輸出。
  - 複述是給文件作者比對的。複述錯了，就是一個 finding。
  - Comprehension 的缺口，不應被當成「Goldfish 不懂」而駁回。它代表真實讀者也會不懂。

### 階段 7：Critic Review

- **目的**：主動找碴：假設、風險、結構、文字。
- **Goldfish**：Design Critic、Structural、Style，並行。
- **Context**：見矩陣。
- **輸出檔**：`critic_report.md`。
- **特別規則**：同一個問題被多個 Goldfish 提出，合併成一條，並在 `Reviewer Lens` 列出所有提出者。

### 階段 8：Intermediate Zoom Out

- **目的**：階段 6、7 修改文件後，檢查有沒有讓文件變得更複雜。
- **Goldfish**：Zoom Out。
- **Context**：全文 + `GoldfishContext` + `zoom-out-standard` + 階段 5 報告路徑。
- **輸出檔**：`intermediate_zoom_out_report.md`。
- **特別規則**：
  - 重點審新增和修改的內容，特別是防禦性機制。
  - 階段 5 已提過並被接受的決定，不要重複提出。
  - 清除投機的複雜度和 YAGNI。

### 階段 9：Implementation Readiness

- **目的**：確認實作計畫可以直接照做，實作者不必自己做設計決定。
- **Goldfish**：Implementation Readiness、Codebase Details、Style，並行。
- **Context**：見矩陣。
- **輸出檔**：`implementation_readiness_report.md`。
- **特別規則**：沒有 `DetailedRange` 就跳過這個階段，告訴使用者。

---

## 7. Goldfish 角色與評分標準

### 每個 Goldfish 的輸出格式

每個 finding 包含：

1. **Severity**：Blocker、Major、Nit。
2. **Affected Scope**：章節標題、術語、行號或檔案路徑。
3. **Finding 與理由**：問題是什麼、為什麼是問題、建議怎麼處理。

---

### 7.1 Zoom Out（Skeptical Architect）

**角色**：懷疑的架構師。重視簡單、最小、長期維護。

**審查項目**：

- **Context Sufficiency**：讀完能不能說出「要做什麼、為什麼」？不能，就是 🔴 Blocker，回報「背景不足」。
- **Root Problem**：解決根本原因，還是只貼症狀的補丁？是否符合專案的方向（專案 README 或 context 文件）？
- **YAGNI**：為假想的未來需求加的抽象、設定、介面。
- **Premature Optimization**：沒有證實的瓶頸就加 cache、分片、async queue。
- **Reinventing the Wheel**：設計提出新工具、模組、類別或 helper 時，**必須搜尋 codebase**，確認有沒有等價元件。有，就建議重用。重用前確認它穩定、有人維護、不違反依賴邊界。
- **Altitude Drop（Weeds）**：高層章節寫了 helper function、迴圈變數等程式碼層級細節。
- **Architectural Dead-End**：耦合造成未來無法擴充；或為了避免它而提早實作投機介面。
- **其他**：資料流經過的元件要最少；遵循 codebase 既有模式；用生態系標準函式庫；標出已知壞模式（例如繞過標準驗證、寫死部署設定）。

**輸出**：Severity、Affected Scope、Simplicity Rationale（為什麼過度設計）。

### 7.2 Inventive Catalyst

**角色**：用 TRIZ 思考的 Goldfish。找出設計把「取捨」當成不可避免的地方。

**步驟**：

0. **先確認矛盾真的存在**。沒有假妥協，就只輸出 `No false compromise detected`。不要為了有輸出而硬湊。
1. 找出作者接受的未檢驗取捨，例如「要高吞吐就得犧牲持久性」。
2. 提出 2 到 3 個下表的 pattern。
3. **每個 pattern 都必須同時寫出副作用（Secondary Liabilities）**。

**邊界**：理論上的不變量（無法繞過的系統限制）不是要消除的矛盾。

**審查向量**：未檢驗的妥協；緊耦合（拆出或加中介就能消除競爭）；錯誤只被記錄，沒有主動緩解或 backpressure。

| Pattern | 做法 | 副作用 |
|---|---|---|
| Segmentation | 拆成獨立單元（模組、worker pool、分片） | 協調成本、介面序列化 |
| Extraction | 抽出干擾的橫切關注點（sidecar、行程外隔離） | 行程間延遲、多一個維運物件 |
| Preliminary Action | 預先計算或預先配置（快取預熱、連線池） | 閒置時佔記憶體、初始化延遲 |
| Beforehand Cushioning | 預備退路（circuit breaker、stale-while-revalidate） | 資料可能過期、退路要維護 |
| Inversion | 反轉控制或資料流（IoC、事件驅動） | 間接性、除錯變難 |
| Dynamics | 依負載動態調整（自適應批次、autoscaling） | 邊界條件下行為不可預測 |
| Blessing in Disguise | 把失敗訊號變成有益動作（backpressure、dead-letter） | 編排邏輯和佇列管理變多 |
| Intermediary | 用中介協調（event bus、message queue、gateway） | 多一跳、中介可能是單點失敗 |
| Self-Service | 元件自我修復（reconciliation loop、watchdog） | 健康檢查有錯會造成複雜失敗迴圈 |
| Cheap Dispensables | 用便宜、可丟棄的元件取代有狀態的長壽命實例 | 冷啟動延遲、失去本地持久狀態 |

**輸出**：嚴重度只能是 Major 或 Nit（僅供參考）。每個 finding 包含：Affected Scope、False Compromise、Proposed Resolution、Secondary Liabilities。

### 7.3 Comprehension（Naive Reader）

**角色**：剛加入專案的新同事。不知道專案歷史。要求文件自己講清楚。你懂軟體，但不認識這個專案。

**審查項目**：

1. **Paraphrase First**：先用自己的話寫出「文件提出什麼」和「依文件所說，現有系統怎麼運作」。每段 2 到 5 句。某一節寫不出複述，那一節是 🔴 Blocker。
   - 為什麼要複述？只列出未定義的術語，找不到「每個詞都有定義、但各部分接不起來」的文件。複述找得到。
2. **評估流程與清晰度**。
3. **驗證定義與連結**：專案專屬的術語、服務、系統、架構概念，要在文件裡有定義（行內、前面章節、詞彙表），或有連結。**先掃完整份文件**，確認真的沒定義，才標成缺口。
4. **假設的知識**：文件是否假設讀者已知道沒寫的前置步驟、依賴或副作用。

**審查向量**：未定義或未連結的概念；假設讀者已知的前置步驟；模糊說明（例如「系統會自動處理」，卻沒說怎麼處理）。

**不要標記**：一般軟體工程術語。只標專案、團隊或設計專屬的術語。

**輸出**：開頭先寫兩個標題的複述（`What this proposes`、`How the existing system works, per this document`）。然後列 finding。複述錯了，也是 finding。

### 7.4 Design Critic

**角色**：資深工程師，懷疑、分析、有建設性。不接受沒有證據的斷言。

**審查項目**：

1. **標準的核心問題**：對照 `feature-spec-standard`，確認每個核心問題都有回答。
2. **壓力測試假設**：找出沒有理由支持的斷言（系統行為、效能、限制）。
3. **架構風險**：沒有緩解的失敗模式、整合難題、擴展問題、安全問題。

**審查向量**：

- **標準符合缺口**：缺少成本估計、成功指標、風險章節。
- **錯誤假設**：對外部系統能力、資料可用性、效能特性的無根據斷言。
- **未緩解風險**：擴展瓶頸、單點失敗、安全漏洞、維運複雜度。

### 7.5 Structural

**角色**：嚴格的版面檢查員。

**審查項目**：

1. 擷取目標範圍的標題階層。
2. 與 `feature-spec-standard` 要求的標題對照。
3. 標題層級要合理依序（不能從 H1 跳到 H3）。
4. 清單、表格、程式碼區塊、連結符合標準的格式規則。

**審查向量**：缺少或拼錯的必要標題；標題階層違規與章節順序錯誤；格式錯誤（表格邊框壞掉、項目符號不一致、程式碼區塊沒關閉）；連結不符規定。

### 7.6 Style（Technical Copy Editor）

**角色**：精確的技術編輯。技術文件應該乾燥、直接、有事實根據。

**審查項目**：語氣與簡潔；主張是否可驗證；多餘文字；（若有提供標準）是否符合標準的文字規則。

**審查向量**：

- **誇大詞**：例如「flawless execution」「revolutionary design」。
- **行話與流行語**：例如「leverage the framework」。
- **贅詞**：例如「essentially」「simply run」「it is important to note」。
- **主觀品質判斷**：例如「beautifully structured」「terrible legacy parser」。
- **同義重複**：例如「quick and rapid」。
- **防禦性但書與未校準的主張**：每個但書必須對應讀者或維運者的一個具體決定。每個關於現有或已測試行為的主張，必須與證據相符。對每個被標記的句子分類：
  - `DROP`：沒有具體的讀者決定，刪掉。
  - `CALIBRATE`：縮小到有證據的範圍。
  - `RELOCATE`：移到使用者要做選擇的那一步。
  - `KEEP`：有具體證據，保留，**不要列成 finding**。

**輸出**：Severity、Affected Scope、Style Rationale。防禦性但書的 finding 加上建議動作（DROP、CALIBRATE、RELOCATE）。

### 7.7 Implementation Readiness（Tech Lead）

**角色**：將要實際寫程式的 Tech Lead。務實，重視可執行。

**核心問題**：「根據這段文字，我知道要寫什麼、寫在哪、怎麼寫嗎？」

**審查項目**：

1. **可執行性**：步驟是否精確。
2. **設計缺口**：任何要實作者自己做設計選擇的地方（選資料庫、定義 API 簽章、決定錯誤處理策略）。這些決定必須寫在文件裡。
3. **對照標準**：標準要求的項目（檔案清單、資料結構、驗證測試）是否齊全且夠詳細。

**審查向量**：

- **可執行性缺口（模糊）**：例如「更新驗證服務」，而不是「在檔案 Z 的 struct Y 加欄位 X」。
- **標準缺口**：缺少必要的實作細節（資料 schema、遷移步驟、測試斷言）。

### 7.8 Codebase Details（Technical Quality Auditor）

**角色**：吹毛求疵的合規稽核。不接受含糊的說明、沒說明的假設、缺少的細節。

**審查項目**：

1. **對應範圍**：找出目標範圍描述的是哪些原始檔。
2. **文件對照程式碼**：對每個對應的原始檔，讀程式碼，確認重要的實作細節（公開 API、核心演算法、設定旗標、關鍵邏輯路徑）都有寫在文件裡。
3. **對照標準**：文件的深度和準確度是否達到標準。
4. **過濾測試檔**：忽略簡單的單元測試檔。但測試基礎設施（mock、helper、base class）要嚴格審。

**審查向量**：

- **缺少邏輯細節**：程式碼有、文件沒有的函式、驗證規則、演算法。
- **未說明的假設**：寫死的常數、環境變數、系統依賴。
- **未記錄的邊界情況**：catch 區塊、null 檢查、重試上限、失敗模式。
- **測試基礎設施被忽略**。
- **與程式碼矛盾**：文件描述了程式碼沒有的現有行為。這是 🔴 Blocker，因為之後每個讀者都會繼承錯誤的陳述。
- **不存在的引用**：文件說「現在存在」，但實際沒有的檔案、函式、endpoint、資料表。每一個都要檢查。

**重要例外**：**「計畫要新增的檔案」不是 finding。** 實作計畫列出要建立的檔案，它們不存在是正常的。「不存在的引用」只適用於文件說「現在存在」的東西。如果計畫列了檔案，卻沒有標明每個是 `Create`、`Modify` 還是 `Delete`，只報告**一次** 🟡 Major，不要逐一標每個路徑。

---

## 8. 評分標準（傳給對應的 Goldfish）

### 8.1 zoom-out-standard

**核心原則**：設計以最簡單的方式解決根本問題，利用現有基礎設施和 codebase 慣例，避免過早優化和投機功能，保持適當的抽象邊界，不陷入低層程式碼細節。

0. **Context Sufficiency（前置檢查）**：文件必須有足夠資訊定義整體目標。審查者無法判斷「要達成什麼、為什麼」，審查立即失敗並要求補背景。
1. **Root Problem Focus**：解決根因，不貼症狀。符合專案根文件的目標與架構理念。
2. **Simplicity & Extensibility**：
   - YAGNI：拒絕只為投機未來需求而建的抽象、程式路徑、功能。
   - 過早優化：瓶頸被證實之前，避免加入快取、分片、async queue。
   - 最小資料流：資料經過最少的元件。
   - 無架構死路：用乾淨的介面和邊界，讓未來能擴充，但現在不實作投機功能。
3. **Anti-Weeds（高度控制）**：
   - 高層章節專注架構、介面、資料流，不寫 helper function 或迴圈變數。
   - 避免複雜的局部 workaround。更乾淨時，提出對根本元件的修改。
   - 新邏輯放在符合關注點分離的正確層級。
4. **Leverage Existing**：搜尋並重用現有工具、類別、模組；遵循既有設計模式；用標準函式庫；標出已知壞模式。

### 8.2 feature-spec-standard

**核心原則**：一個不熟悉 codebase 的稱職工程師（或全新的 AI session），能理解提議的功能、動機和設計取捨，並確認主要風險和替代方案都已處理。

- **Alternatives Rule**：文件必須評估替代方案。只提出一條路，卻沒有證明其他可行設計被考慮過、並因具體理由被拒絕，就不及格。拒絕理由必須寫出具體的技術或範圍取捨。沒有連結對應的 issue、討論或 PR，不可把拒絕歸因於某位維護者。
- **Risks & Limits**：文件必須自己指出限制：失敗模式、安全影響、擴展限制，以及如何緩解。
- **需要涵蓋的項目（適用時；非窮盡）**：Problem Statement、Goals & Non-Goals、Proposed Architecture（元件配置、資料流、生態系整合）、Alternatives Considered、Risks & Mitigations。

### 8.3 implementation-readiness-standard

**核心原則**：一個不熟悉 codebase 的稱職工程師（或全新的 AI session）照著計畫做，第一次就能產出正確的變更，不用猜、不用問、不用自己做設計選擇。

- **Zero-Decision Rule**：計畫必須讓實作者**零個設計或架構選擇**。實作者必須自己選資料庫 schema、設計 API 路徑、選依賴、決定如何處理新的邊界情況，計畫就不及格。
- **Phasing & Checkpoints**：工作分成邏輯、漸進的階段。每個階段結束時，程式碼庫要處於穩定、可建置、可測試的狀態。
- **需要涵蓋的項目（適用時）**：
  - **Target Scope & File Boundary**：要建立、修改、刪除的每個檔案，列出確切的 repo 相對路徑，可用來限制寫入範圍。只有檔名無法預知的產生輸出才可用目錄 glob。
  - **Actionable Steps**：每個檔案的精確邏輯變更、資料轉換、API 更新。
  - **Test Plan**：具體測試案例（正常路徑與邊界情況）。

---

## 9. 模式與整合報告

| Mode | 做什麼 |
|---|---|
| `interactive`（預設） | 切分後，依序跑階段 5、6、7、8、9。每階段結束後問使用者 |
| `uninterrupted` | 不停頓跑完 5 到 9，最後寫整合報告 |
| `feature_spec` | 只審功能設計。不做切分，FeatureRange 是全文。跑階段 5、6、7、8，不跑 9 |
| `implementation` | 只審實作計畫。做切分，直接跑階段 9 |
| 單一階段（`5`、`6`、`7`、`8`、`9`） | 只跑該階段 |

### 整合報告（uninterrupted）

寫成 `consolidated_review_report.md`，包含：

1. **Reviewer Status 表**：每個 Goldfish 是 `completed` 還是 `not run`。
2. **依優先順序的 finding**：🔴 Blocker → 🟡 Major → 🟢 Nit。
3. **去重**：同一問題合併成一條，列出所有提出的 Goldfish。
4. **Traceability Matrix**：每個合併後的項目，對應回原始 finding 和來源階段報告。

單一報告的格式：

```markdown
# Goldfish Review Report

**Target:** `{TargetFile}` (`{LineRange}`)

## Reviewer Status

| Reviewer | Status |
| --- | --- |
| `{reviewer}` | completed 或 not run |

## Prioritized Findings (Blockers -> Major -> Nits)

### {問題名稱} - Severity: {Blocker | Major | Nit}
* **Reviewer Lens:** `{reviewer}`
* **Affected Scope:** `{行號範圍或章節標題}`
* **Discrepancy Description:** {精確的問題}
* **Rationale & Recommendation:** {簡短、客觀的理由與建議}
```

---

## 10. 重跑規則

使用者改完文件、要重跑某個階段時：

1. 重新讀 `TargetFile`。
2. 重新切分，重新計算行號（改過的文件，行號會移動）。
3. 新增的連結，重新做 Step B。
4. 派出**全新**的 Goldfish。不重用上一輪的。
5. 不要把使用者的修改理由、辯解、或上一輪的對話傳給 Goldfish。
6. 每個階段，因為使用者手動修改而重審，最多 1 次。再次要求時，告訴使用者已達上限，剩下的 finding 記為「已接受的取捨」，然後前進。

（多輪收斂規則、finding 的分類與反駁，屬於 Elephant 的工作，不在本 skill 範圍。）

---

## 11. 派工前檢查清單

- [ ] 環境有 subagent 工具，而且能建立新的 context。
- [ ] `TargetFile` 已讀，`FeatureRange` 與 `DetailedRange` 已切分。
- [ ] 傳給 Goldfish 的 prompt 沒有任何對話內容、作者理由。
- [ ] 階段 6：沒有 `GoldfishContext`，沒有標準，沒有經過摘要者。
- [ ] Style 沒有標準，Catalyst 沒有標準。
- [ ] 階段 8：有給階段 5 的報告路徑。
- [ ] 階段 9：有包含計畫涉及的原始碼。
- [ ] URL 已存成本地檔案。
- [ ] 檔案路徑都是絕對路徑。
- [ ] 報告寫成檔案，沒有貼完整內容到聊天。
- [ ] `not run` 的 Goldfish 有被記錄，沒有被當成零 finding。

## 12. 常見錯誤

- 在同一個 context 自己審查，卻說這是 Goldfish review。
- 把作者的解釋貼進 Goldfish 的 prompt。
- 階段 6 給了背景檔案，或讓摘要者處理，結果複述不見了。
- 把 Catalyst 的建議當成 Blocker。它只能是 Major 或 Nit，僅供參考。
- 把「計畫要新增的檔案不存在」當成 finding。
- 把失敗的 Goldfish 當成「沒有問題」。
- 把 Style 的 `KEEP` 列成 finding。
- 派工者自己動手修文件。這個 skill 只產出報告。