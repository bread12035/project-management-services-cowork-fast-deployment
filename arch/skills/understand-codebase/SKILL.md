---
name: understand-codebase
description: 解析 Python codebase：列出 .py 檔、用 ast 抽 import 關係、找出變動檔案，再由你寫出每個檔案在做什麼、怎麼切入、怎麼讀，最後驗證並輸出 .codegraph/code-graph.json（可交給 Code Review 畫系統架構圖）。說「understand codebase」「解析 codebase」「這個 repo 在做什麼」「每個 py 在做什麼」「畫 import 圖」「從哪裡開始讀」時使用。
---

# understand-codebase：看懂一個 Python codebase

只用 Python 標準庫，不需要裝套件、不連網。腳本做「確定的事」（列檔、import、hash、驗證），你做「要判斷的事」（每個檔案做什麼、怎麼讀、分層、閱讀路線）。

**輸出**：`.codegraph/code-graph.json`。它有：每個 .py 的用途與切入方式、import 邊、分層、閱讀路線、入口與循環依賴。格式見 `references/graph-schema.md`。

`SKILL_DIR` = 這個 skill 的資料夾。所有指令在**專案根目錄**執行。

## 流程（5 步）

| 步 | 做什麼 | 誰 |
|---|---|---|
| 1 | 列出 .py、算 hash、比對上次結果找出變動檔，切成批次 | `scan.py` |
| 2 | 用 `ast` 抽 import 關係、符號、入口線索、層級、循環 | `imports.py` |
| 3 | 讀 `overview.json`，掌握全貌 | 你 |
| 4 | 每批讀原始碼，寫每個檔案的描述；最後寫全域描述 | 你 |
| 5 | 合併、檢查、寫出 `code-graph.json` | `validate.py` |

### 步驟 1–2：掃描與 import
```bash
python3 SKILL_DIR/scripts/scan.py                 # 加 --full 重做全部；--exclude "docs/*,legacy/*" 排除
python3 SKILL_DIR/scripts/imports.py              # 非標準佈局可加 --import-roots ".,backend"
```
- 有 `.git` 時用 `git ls-files`（會遵守 .gitignore），否則走訪資料夾。
- 同一輪**不要重跑 scan.py**：它會清空 `work/batches` 和 `work/semantic`。
- 結果在 `.codegraph/work/`：`scan.json`、`facts.json`（全部事實）、`overview.json`、`batches/batch-N.json`。

### 步驟 3：看全貌
讀 `.codegraph/work/overview.json`：檔案數、套件、入口候選、循環、第三方套件、各層級的檔案。
- `entryCandidates`：有 `main` 守衛、CLI、web 路由的檔案。
- `level`：0 = 不依賴別的內部檔（基礎）；數字越大越靠近入口。
- `guessedEdges` > 0：有邊是用「同資料夾」或「後綴比對」猜的（腳本 `sys.path` 的寫法常見），圖上要標示為不確定。

### 步驟 4：寫描述（你的工作）
1. 對每個 `work/batches/batch-N.json`：
   - 先讀這個 JSON（符號、import、被誰 import、入口線索）。
   - 再用 Read **讀每個 .py 原始碼**。事實只是骨架，不要只憑檔名或符號猜。
   - 寫 `batch-N.json` 裡 `writeTo` 指定的檔案：`{"files": [ {...每個檔案...} ]}`。
2. 全部批次寫完，再寫 `work/semantic/global.json`：專案描述、怎麼開始讀、分層、閱讀路線。
3. 欄位定義與範例：`references/graph-schema.md`。寫法與好壞範例：`references/file-analysis-guide.md`（**寫之前先讀**）。

每個檔案要寫：
- `summary`：這個檔案做什麼、為什麼存在（1–2 句）。
- `role`、`layer`、`complexity`、`tags`。
- `howToRead`：`startAt`（從哪裡切入，要具體到函式或類別）、`readBefore`（先讀哪幾個檔，最多 3 個）、`keyPoints`（讀完要懂什麼，2–5 點）、`watchOut`（容易誤會的地方，可省略）。

### 步驟 5：驗證
```bash
python3 SKILL_DIR/scripts/validate.py
```
- 有 `ERROR`：什麼都不會寫出。照訊息改 `work/semantic/*.json`，再跑一次（不用重跑 scan）。
- `warn` 可以先不管，但看一下有沒有指向不存在的檔案。
- 成功後會印出檔案數、邊數、層數。

## 寫描述的規則
- 一定要讀原始碼。不確定的地方寫「不確定」並放進 `watchOut`，不要編造。
- 不要新增或修改 import 邊。邊只來自 `facts.json`。
- 不要把程式碼片段、密碼、token 抄進描述。發現疑似機密：在 `watchOut` 寫「含疑似機密，請移除」，不要貼出值。
- 用短句、白話，一句一個意思。用使用者的語言（預設繁體中文）；檔名、函式名、路徑保持英文。
- 超過 800 行的檔案：先看符號清單，再讀 `startAt` 相關區段與 `main` 區塊，不必逐行讀。
- 空的 `__init__.py` 或幾行的檔案：`summary` 一句話，`startAt` 寫「不用讀」。

## 增量更新
再跑一次 scan → imports：只有 `new` 和 `changed` 的檔案會出現在批次裡，只需描述它們。沒變的檔案由 validate 從上次的 `code-graph.json` 帶過來。
- `global.json` 可以省略（沿用上次的專案描述、分層、路線）。
- 有新檔案要用新分層，或入口改了，才需要重寫 `global.json` 對應的部分（只寫改的那一塊）。
- import 邊每次都會重算，不受影響。

## 限制（要告訴使用者）
- 只支援 Python（`.py`）。腳本需要 Python 3.8 以上；3.10 以上才分得出標準庫與第三方套件（舊版全部算第三方）。`importlib`、`__import__`、字串組成的 import 看不到。
- 沒有函式層級的呼叫圖，只有檔案層級的 import。
- `lazy`（函式內）與 `typeOnly`（`TYPE_CHECKING`）的邊會標記，且不算進循環與層級。
- 分層、角色、描述是你的判斷，在使用者確認前都是草稿。
- hash 只用來偵測原始檔變動，與 PM 的文件 hash 無關。

## 完成後回報（8 行內）
檔案數與行數、入口 3 個以內、循環依賴數、猜測的邊數、警告數；最後說明 `.codegraph/code-graph.json` 在哪裡，可以交給 Code Review 畫圖。不要貼整份 JSON。
