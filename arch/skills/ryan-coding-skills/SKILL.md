---
name: "ryan-coding-skills"
description: "五階段 coding 流程：需求（grill 訪談寫 plan.md、set-acceptance-criteria 建立 feature_list.json）、系統設計、開發（單一 agent、不用 TDD）、測試、驗證（寫 docs/verification.md，含 security-review）。要開發功能、改既有程式、或說 ryan-coding-skills 時使用。"
---

# ryan-coding-skills：需求（含驗收標準）→ 系統設計 → 開發 → 測試 → 驗證

一個 agent 走完五個階段，不開子 agent。唯一的例外：階段 2 結尾，使用者同意時，由 `elephant-goldfish-doc-reviewer` 開唯讀的 Goldfish 子 agent，審查設計文件。

產出集中在這幾個地方：

- `docs/plan.md`：需求與設計
- `docs/feature_list.json`：驗收標準清單（階段 1 的 1b 產生）
- `docs/verification.md`：驗證報告（與 plan.md 放在一起）
- `deploy/`：部署 YAML
- `docs/design-review/`：設計審查報告（使用者選擇審查時才有）
- 聊天室的 PR job card：每個 leaf feature 一張，由 `/pr-diff-review` 在 code verify 通過後產生（階段 5 之後，規則 4）

每個階段結束時，用兩三句話回報結果，然後停下，等使用者說「繼續」。

分支流程固定：`feature/<feature-id>-<slug>` → `dev` → `main`（或 `master`）。不直接在 dev、main、master 上 commit。專案沒有 `dev` 時，先反問使用者，同意後從 main 建立 `dev` 並推到遠端。一個 feature 分支對應一個 feature 開發。`dev → main` 一定由工程師發起，見階段 3 規則 4。

階段 4 與 5 的測試、lint 掃描（預設 Ruff，必要時加 Semgrep，由階段 3 的〈Lint 工具選擇〉決定）、安全審查，交給 `code-sanity-security-check`。

## 開始：判斷現在在哪個階段

讀 `docs/plan.md` 最上面的 `## 狀態`。每個階段結束、回報之前，先把 `## 狀態` 改成「階段 N 完成」（N 是 1 到 5）。階段 3 開發中寫「階段 3 進行中」。狀態和檔案對不上時，以檔案為準，並告訴使用者。

- 沒有 plan.md：階段 1（1a 需求訪談）
- 有 plan.md、沒有 `docs/feature_list.json`：階段 1（1b 驗收標準）
- 有 feature_list.json、沒有「設計」段：階段 2
- 有設計、程式未完成：階段 3
- 程式完成、檢查未通過：階段 4
- 檢查通過：階段 5

使用者指定階段時，照他說的做。

## 階段 1：需求與驗收標準

階段 1 分兩步：1a 用 grill 把需求問清楚，1b 用 `set-acceptance-criteria` 把「做好」寫成可檢查的標準。1a 結束後不停下，直接進 1b。兩步都完成，才做階段 1 的結束回報。

### 1a：需求訪談

用 grilling 訪談把需求問清楚。如果有 `/grill-me`，直接呼叫它。沒有的話，照下面做：

- 把需求看成決策樹：每個決定都會長出下一層決定。
- 每一輪，把「現在就能問」的問題一次問完。要等其他答案才能問的，留到下一輪。
- 每題編號，附上你的推薦答案。措詞要讓使用者回「好」就等於接受。
- 事實自己查：程式碼、設定、既有文件。只問「決定」，不問查得到的事。
- 決策樹走完、沒有默默假設任何事，而且使用者確認後，才結束。

寫成 `docs/plan.md`（沒有 `docs/` 就建立）：

```
## 狀態
階段 1a 完成

## 目標
一句話。

## 範圍與不做的事

## 驗收條件
1a 先留空。1b 完成後填一行：見 `docs/feature_list.json`。

## 限制與假設
含部署與 infra 的假設。階段 5 會向使用者確認。

## 決策紀錄
問題 → 答案。

## 已知的短解
暫時只能這樣做的地方。階段 5 會逐項檢查。
```

### 1b：驗收標準

呼叫 `set-acceptance-criteria`。它會建立 `docs/feature_list.json`：功能面與系統面的驗收標準，合計最多 20 條，並逐條請使用者認可。

輸入從 plan.md 整理，不要請使用者重講：

- Goal：`## 目標`
- Context：`## 範圍與不做的事` 與 `## 決策紀錄` 裡的資料、環境、使用者、規模
- Constraints：`## 限制與假設`，加上「不做的事」

做法：

1. 把上面三項整理好，交給 `set-acceptance-criteria`，並告訴它：需求訪談已在 1a 完成，不重做。它的 Step 0 只有「寫不出 pass 或 fail」（缺數字門檻、缺環境說明）才反問，plan.md 已有答案的事不重問。它的 Step 4 逐條確認照常進行。
2. 它的逐條確認結束、`docs/feature_list.json` 寫好之後，回到 plan.md：
   - `## 驗收條件` 改成一行：見 `docs/feature_list.json`
   - `## 狀態` 改成「階段 1 完成」
3. 這一步不做系統設計。標準只寫結果，不寫怎麼做。
4. 環境沒有 `set-acceptance-criteria` 時，告訴使用者，不要自己簡化成幾句驗收條件。

## 階段 2：系統設計

1. 先讀 `docs/feature_list.json`，再呼叫 `plan-system-design`，依它的原則設計。設計要讓每一條標準做得到。標準有問題時，回報使用者，不要自己改。使用者同意要改時，回到 1b，重新呼叫 `set-acceptance-criteria`（檔案已存在，它會先問是否覆蓋），並在 `## 決策紀錄` 記一行：改了什麼、為什麼。改完後，已經是 `true` 的 `passes` 要重新驗證。
2. 先命名資料形狀，再談模組。
3. 需求不瑣碎時，提出兩種結構（型別、介面、模組邊界），列出取捨，給推薦，讓使用者選一個。瑣碎時，直接寫一種。
4. 寫進 plan.md 的 `## 設計`：
   - 模組與介面
   - 資料形狀
   - 要刪除或重用的既有東西
   - `deploy/` 要有哪些 YAML
   - `docs/feature_list.json` 每一條標準（F、S）打算怎麼驗
   - 不變條件（2 到 3 條）：從 `plan-system-design` 的「設計決定 → lint 規則」挑出，只看幾行程式碼就能判斷對錯的。只寫條件本身，不指定工具；工具由階段 3 的〈Lint 工具選擇〉決定
   - 替代方案：步驟 3 比較過的結構，以及沒選的具體理由
   - 風險與緩解：失敗模式、安全影響、擴展限制
5. 寫完後，在階段 2 的結束回報裡，詢問使用者要不要做設計審查。見下面〈設計審查〉。

使用者說看不懂時，呼叫 `wait-what`，用白話重講。使用者說不懂為什麼要這樣做時，呼叫 `wait-why`，回到目的。需要時才呼叫，不要主動多用。

### 設計審查（階段 2 結尾，可選）

設計寫完後，在階段 2 的結束回報裡問使用者：要不要用 `elephant-goldfish-doc-reviewer` 確認設計文件。使用者回答前，不進階段 3。

問法要附推薦答案，讓使用者回「好」就等於接受：

- 需求不瑣碎、改動影響大、或設計有不確定的取捨：推薦審查。
- 需求瑣碎、設計只有一種寫法：推薦略過。審查會開多個子 agent，小改動不一定划算。

使用者說要審查時：

1. 呼叫 `elephant-goldfish-doc-reviewer`。
2. 審查對象：`docs/plan.md`。
3. 模式：`feature_spec`（只跑階段 5 到 8）。plan.md 沒有「實作計畫」段，階段 9 沒有東西可審。這個模式每個階段結束都會問使用者要不要繼續，把問題轉給使用者，不替他決定。
4. `GoldfishContext`：設計裡「要刪除或重用的既有東西」所在的原始碼路徑。
5. 報告放 `docs/design-review/`，不要放專案根目錄。派工時在 prompt 裡指定輸出路徑；Goldfish 沒有這個參數時，審查完把報告檔搬進該資料夾。
6. 不要把這次對話、訪談內容、你的理由給 Goldfish。它要讀的是文件。
7. 環境沒有 subagent 工具時，不要假裝審查。告訴使用者，然後略過。

審查完：

- 回報每個階段的 🔴🟡🟢 數量與報告路徑。不自動修。
- 使用者挑要處理的項目。你把它們修進 plan.md 的 `## 設計`。
- 沒挑的，記進 `## 決策紀錄`：問題 → 不處理，原因。
- 「看不懂」類的發現（Comprehension）不要反駁。文件讀不懂，就改文件。
- 使用者想重審時，再呼叫一次 `elephant-goldfish-doc-reviewer`。
- 在 `## 決策紀錄` 記一行：設計審查做了，或略過。

## 階段 3：開發

單一 agent，不用 TDD，不先寫測試。照 plan.md 的設計與 `docs/feature_list.json` 的驗收標準寫，以最小改動為原則。

`docs/feature_list.json` 只有 `passes` 可以改，其他欄位不動。`passes` 在階段 4 與 5 有證據後才改，開發時不改。

開工前，如果 `docs/verification.md` 已存在，先讀它。把裡面列的問題，以及「建議新增的 lint 規則」，當作這輪的候選待辦，向使用者確認要修哪幾項、要加哪幾條規則。

### 開工前：feature 分支與範圍（每個 feature 開工前做一次）

1. `git branch -a` 看分支。沒有 `dev` 時，先反問使用者，同意後從 main（或 master）建立 `dev` 並推到遠端。目前在 dev、main、master 上時，不直接改，先切出 feature 分支。
2. 一個 feature 分支對應一個 feature 開發。分支名 `feature/<feature-id>-<slug>`，從 `dev` 切出。
3. 寫程式之前，仍要問使用者：這個 feature → dev 的 PR，範圍要多大？用 AskUserQuestion 問，推薦的放第一個並標 (Recommended)，措詞要讓使用者回「好」就等於接受。問題裡附上查到的事實：feature id、AC id、預估要動的檔案。選項：
   - 一個 leaf feature 完成，且檢查指令乾淨（推薦）：AC 一對一。
   - 一個 job card（任務）完成：PR 最小，但數量多。
   - 自訂範圍：使用者說明（例如「只做 API，不做頁面」）。
   之前回答過時，把上次的答案放第一個當推薦，仍要問。
4. 答案記進 plan.md 的 `## 決策紀錄`：feature id、範圍、分支名。這就是「設定好的範圍」。範圍滿足後進入階段 4、5；code verify 完成且通過後，才用 `/pr-diff-review` 出卡（規則 4）。階段 3 結束時不出卡。

### 規則 1：註解

預設不寫註解。名稱、型別、結構說得清楚的，就不用註解。

只留下給人類讀者看的註解：為什麼這樣做、不明顯的限制或不變條件、外部系統的怪行為。

不要寫這些，因為它們會被後續的 agent 複製，讓之後的程式更爛：

- 複述程式在做什麼
- 階段旁白
- TODO、HACK、FIXME 這類指令
- 替短解辯護的理由（「先這樣」「暫時」「workaround」）
- 告訴後續 agent 該怎麼寫的指示

需要寫理由來替一段程式辯護時，先問：能不能改成不需要辯護？能就改。不能改，就不放註解。把它記進 plan.md 的「已知的短解」，並告訴使用者。

順手刪掉你動到的範圍內，舊的、無意義的註解。

### 規則 2：Lint

- 專案要有一個檢查指令（例如 `scripts/check`），內容是 lint、型別檢查（有的話）加 unit test。lint 用哪個工具，依〈Lint 工具選擇〉決定：Ruff 用 `ruff check` 加 `ruff format --check`；選了 Semgrep 時，再加 `semgrep --config lint/semgrep/ --error`。沒有就建立，並把指令記進 plan.md。
- 每次 commit 前跑它。有錯就自己修，再跑，直到乾淨。連續三輪修不好，停下來回報，不要用 `noqa`、`type: ignore`、`eslint-disable` 繞過。
- 每次修 bug 或做改進後，問：這類錯誤能不能由機器檢查？
  - 能：先找 Ruff 有沒有現成規則（`ruff linter`、`ruff rule <代號>`）。有，就在 `pyproject.toml` 的 `select` 打開它，或用可設定的規則（例如 `banned-api`）。先清掉現有的違規，再把規則接進檢查指令。
  - Ruff 沒有，且專案選了 Semgrep：寫一條 Semgrep 規則，放 `lint/semgrep/<id>.yaml`，旁邊放同名 `.py` 範例，用 `# ruleid:` 標違規、`# ok:` 標合規。錯誤訊息要寫明怎麼修。先清掉現有的違規，再把規則接進檢查指令。
  - Ruff 沒有，且專案沒選 Semgrep：不要自己加 Semgrep。把它記進 verification.md 的「建議新增的 lint 規則」，由使用者決定要不要改選 Ruff + Semgrep。
  - 不能：不要硬寫。

### Lint 工具選擇（規則 2 的前置，開工前做一次）

預設用 Ruff。Ruff 能覆蓋大部分不好的 pattern，Semgrep 只在 Ruff 表達不了時才加。先評估，再反問使用者。

非 Python 專案不適用 Ruff。把 Ruff 換成該語言的主流 linter，流程相同。

1. 從 `docs/plan.md` 的設計（含「不變條件」）與 `docs/feature_list.json` 的系統面標準（S），列出「希望機器擋住」的 pattern。例如：吞掉例外、可變預設參數、寫死密鑰、用 `print` 取代 logger、禁用的舊函式、模組依賴方向。
2. 逐項判斷 Ruff 能不能表達。用 `ruff linter` 看有哪些規則群，用 `ruff rule <代號>` 看單條規則。常見對應：
   - 常見錯誤與危險寫法：`F`、`B`、`E`
   - 安全問題：`S`
   - 舊語法與可簡化的寫法：`UP`、`SIM`
   - 複雜度：`C90`、`PLR`
   - 禁用特定 API：`TID251`（`banned-api`）
   - 排版與 import 排序：`ruff format`、`I`
   不確定的，用小範例實測，不要憑印象。
3. Ruff 通常表達不了的有三類：專案專屬的程式碼 pattern（例如「呼叫 A 時必須帶參數 B」）、跨檔案或跨函式的資料流、模組依賴方向。依賴方向也可以考慮 import-linter。
4. 整理成一張表（pattern／Ruff 代號或「無」／結論），再下結論：
   - 全部或大部分被 Ruff 覆蓋：推薦只用 Ruff。
   - 有重要 pattern Ruff 表達不了：推薦 Ruff + Semgrep，Semgrep 只放 Ruff 表達不了的規則。
   結論要有表當證據。不要因為「Semgrep 比較彈性」就推薦它。
5. 用 AskUserQuestion 反問使用者。選項：「只用 Ruff」、「Ruff + Semgrep」。推薦的放第一個，並標 (Recommended)。問題裡附上第 4 步的表與結論。使用者回答前，不寫程式。
6. 把選擇與理由記進 plan.md 的 `## 決策紀錄`。
7. 設定：
   - 選了 Ruff：在 `pyproject.toml` 固定 Ruff 的版本，並明確寫 `select`，不要依賴預設規則。Ruff 的預設規則會隨版本改變（v0.16.0 一次增加了數百條），沒固定版本的 CI 會在升級時突然失敗。
   - 選了 Semgrep：規則放 `lint/semgrep/`，做法見規則 2。

### 規則 3：部署 YAML

- 部署相關設定都放 `deploy/`：服務、環境變數、設定注入、資源、排程。
- 依 plan.md 的設計寫。不放密鑰，用引用。
- 還不確定的值（DB 位置、資源大小、網域等），用明顯的佔位值，並寫進 plan.md 的「限制與假設」。不要猜一個看起來很真實的值。

### 規則 4：PR 與 job card（pr-diff-review）

- 範圍在「開工前」問過了，答案在 plan.md 的 `## 決策紀錄`。範圍滿足、檢查指令（規則 2）乾淨，並且階段 4、5 的 code verify 完成且通過（`docs/verification.md` 已寫好、沒有阻擋項）後，才用 `/pr-diff-review`。階段 3 結束時不出卡。
- PR 方向固定：`feature/* → dev`。目標不能是 main 或 master。
- `dev → main`（或 master）一定由工程師發起。agent 只能在 feature 合併進 dev 後問一句「要不要發佈 dev → main？」；沒有工程師明確說「發佈」，不開 PR、不合併。排程或無人值守時不問、不開。工程師發起後，同樣呼叫 `pr-diff-review`，出 release 卡片：列出這次包含的 feature，`docs/feature_list.json` 還有未通過的條目時用紅字警告。
- 卡片內容：左右對照的 code diff、一段白話說明；後端畫步驟差異，前端畫頁面前後對照。
- 變動超過約 400 行或 8 個檔案時，先反問使用者要不要依 job card 拆成連續 PR，附推薦答案。
- 使用者批准前不合併。批准後，feature 分支合併進 `dev`。要求修改時，回到階段 3 修，並在同一個 PR 更新卡片。
- 卡片一出現就帶著階段 4、5 的檢查證據（測試、涵蓋率、lint、security review）。要求修改、修完重跑檢查後，在同一個 PR 更新同一張卡片，不另開新卡片。
- 環境沒有 `pr-diff-review` 時，告訴使用者，改在回覆裡貼 `git diff --stat` 與一段說明，不要自己簡化成卡片。

## 階段 4：測試

呼叫 `code-sanity-security-check`，模式 `test`，並告訴它：`docs/feature_list.json` 已存在，略過 D1，不產生 `docs/security_scan.md`。

1. 需求清單、重點需求確認、unit test、跑檢查指令、涵蓋率、寫入 `docs/verification.md` 的「測試涵蓋」，全部照 `code-sanity-security-check` 的 A 段做，這裡不重複。檢查指令用階段 3 規則 2 建立的那一個。
2. 回報時貼證據：兩個涵蓋率數字、重點需求中沒有測試或失敗的項目、通過與失敗的數量、失敗的關鍵輸出。跑不起來就說明原因，不要說「應該會過」。
3. 依證據更新 `docs/feature_list.json`：checker 是 `code` 的條目，有證據且通過，才把 `passes` 改成 `true`。證據是對應的測試名稱，或實跑該條 `steps` 的輸出。系統面（S）的標準常常 unit test 加 mock 驗不到，這時實跑 `steps` 並貼輸出。其他欄位一律不改。標準本身有問題時，不改檔，回報使用者。checker 是 `llm_rubric` 或 `human` 的條目，留到階段 5 處理。

## 階段 5：驗證

配合 `deploy/`，檢查它在實際環境站不站得住，並找出短解。

1. **先自己讀。** 讀 `deploy/`、plan.md、設定檔，整理出你已知的部署與 infra 現況。
2. **只問看不出來的。** 照階段 1 的訪談方式，附上你目前看到的版本，請使用者確認或更正。內容包括：
   - 部署在哪裡
   - 用什麼 DB
   - 資料型態與量級
   - 訊息佇列與儲存
   - 環境分離
   - 密鑰管理
   - 監控與告警
   - 回滾方式
   - CD repo 在哪
3. **掃描部署一致性與短解**，範圍是程式加 `deploy/`。TODO 標記、`noqa` 抑制、sleep 重試、吞例外、寫死設定這類 anti-pattern，交給步驟 4 的 `code-sanity-security-check`，這裡不重複掃。這裡只查它不管的：
   - 為相容而並存的新舊兩套、死程式碼
   - 重試後會重複寫入的非冪等操作、缺少 timeout
   - 測試資料或 mock 漏進正式路徑
   - plan.md「已知的短解」逐項核對
   - YAML 與程式不一致，或與使用者確認的 infra 不符（例如資料型態對不上 DB 欄位）
4. **Lint 與安全審查。** 呼叫 `code-sanity-security-check`，模式 `verify`，並告訴它本專案的 lint 工具選擇（只用 Ruff，或 Ruff + Semgrep），以及 `docs/feature_list.json` 已存在，要略過 D2（完成度由步驟 7 依 feature_list 統計）。它會做：
   - lint 掃描，並檢查有沒有被 `noqa`、`nosemgrep` 或放寬規則繞過；Semgrep 規則自測與掃描，只在專案選了 Semgrep 時做
   - 把步驟 3 掃到的 anti-pattern，評估哪些能由 Ruff 現有規則擋住（列出代號）、哪些只能寫成 Semgrep 規則，列成「建議新增的 lint 規則」。專案沒選 Semgrep、卻出現 Ruff 擋不住的重要 pattern 時，在這裡建議改選 Ruff + Semgrep，由使用者決定
   - 機器安全掃描與 `/security-review`

   結果寫進 verification.md 的「Lint 掃描」與「安全審查」兩節。每個發現也加進「需要改進的地方」。不自動修。
5. **對照 `plan-system-design` 的原則**判斷每一項，寫成 `docs/verification.md`：

```
# Verification

## 部署與 infra 現況
使用者確認過的版本。

## 檢查證據
能在本機跑的，跑一次主要流程並貼輸出。

## 測試涵蓋
由 `code-sanity-security-check` 寫入：重點需求表、全部需求表、兩個涵蓋率數字。

## Lint 掃描
由 `code-sanity-security-check` 寫入：lint 結果（Ruff；有選 Semgrep 時加 Semgrep）、不變條件對照、建議新增的 lint 規則。

## 安全審查
由 `code-sanity-security-check` 寫入：機器掃描與 `/security-review` 的結果。沒有發現也要寫「無發現」。

## 需要改進的地方
| # | 位置 | 問題 | 為什麼是問題（對應原則） | 建議改法 | 嚴重度 |

## 未驗證與待確認
每項寫原因。「不確定」不算通過。
```

   檔案要能獨立閱讀：寫清楚專案名，位置用相對路徑。即使這個專案不在 CD repo，把它交給別人也看得懂，可以當參考。
6. **不自動修。** 把清單交給使用者，讓他挑要修哪幾項。選定的回階段 3 修，修的同時照規則 2 看能不能加 lint。修完回來更新 verification.md。
7. **處理 feature_list 剩下的條目。** `llm_rubric` 的條目照 rubric 判定，unknown 不算通過。`human` 的條目交給使用者確認。有證據才把 `passes` 改成 `true`，只改 `passes`。在 verification.md 的「檢查證據」記錄 feature_list 通過幾條、未通過幾條。
8. **（選用）紅軍測試。** 上線前問使用者要不要呼叫 `red-team-error-analysis`（它可以讀 `docs/feature_list.json`）。使用者沒要求就不做。

## 每次回覆的格式

做了什麼、檔案在哪、證據、待使用者決定的事。短句，先講結果。

## 設計來源

- Matt Pocock 的 grilling：決策樹、一輪問完、附推薦答案、事實自己查
- pstack：先命名資料形狀、兩種結構取捨、少而準的註解、要有證據才算完成
- Lauren Tan 的演講 All Code Is Slop (Except Mine)：先定驗收條件、把重複的糾正變成 lint、先清舊範例再加規則、錯誤訊息要說明怎麼修
- google/elephant-goldfish-model：用沒看過對話的 Goldfish 審查設計文件，找出文件沒寫出來的假設
- Anthropic 的 Effective harnesses for long-running agents：feature list 的欄位格式，agent 只能改 `passes`