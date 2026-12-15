# code-graph/1 格式

三個地方會用到 JSON：
1. 你寫的：`work/semantic/files-N.json`、`work/semantic/global.json`
2. 腳本產生的事實：`work/facts.json`、`work/batches/batch-N.json`
3. 最終輸出：`.codegraph/code-graph.json`（給 Code Review 畫圖）

## 1. 你寫的：files-N.json
```json
{"files": [{
  "path": "pm/lib/ops.py",
  "summary": "所有資料庫寫入的唯一入口。把一批變更包成一個交易，重複送出時不會重複套用。",
  "role": "core",
  "layer": "core",
  "complexity": "moderate",
  "tags": ["sqlite", "transaction", "idempotent"],
  "howToRead": {
    "startAt": "從 apply_batch()（第 120 行）開始：它是整個檔案的主流程",
    "readBefore": ["pm/lib/common.py"],
    "keyPoints": ["batch_id 如何避免重複套用", "expect 不符時 skip/warn/abort 的差別", "整批失敗時如何整批還原"],
    "watchOut": ["各種 op 在別的 ops_*.py 註冊，這裡只負責分派"]
  }
}]}
```
| 欄位 | 必填 | 規則 |
|---|---|---|
| `path` | 是 | 要和 `facts.json` 裡的路徑完全一樣 |
| `summary` | 是 | 10–400 字元，1–2 句 |
| `role` | 是 | `entry` 啟動東西（main、CLI、伺服器）／`core` 主要邏輯／`data` 資料庫、模型、讀寫檔／`util` 共用小工具／`config` 設定與常數／`test`／`glue` 套件 `__init__`、轉接／`script` 一次性腳本 |
| `layer` | 是 | 必須是 `global.json` 裡定義過的 layer id |
| `complexity` | 建議 | `simple`／`moderate`／`complex`。沒寫會用腳本的 `complexityHint` |
| `tags` | 否 | 最多 6 個短詞 |
| `howToRead.startAt` | 是 | 具體的切入點。很短的檔案寫「不用讀」 |
| `howToRead.readBefore` | 否 | 最多 3 個，必須是圖裡的檔案路徑 |
| `howToRead.keyPoints` | 檔案超過 30 行時必填 | 1–5 點，每點一句 |
| `howToRead.watchOut` | 否 | 最多 3 點 |

## 1b. 你寫的：global.json
```json
{
  "project": {
    "description": "這個專案是什麼、給誰用（2–3 句）",
    "howToStart": "從哪裡開始讀、先跑什麼、哪些可以先跳過（3–5 句）",
    "architecture": "整體怎麼分工（可省略，3–5 句）"
  },
  "layers": [
    {"id": "entry", "name": "入口", "description": "CLI 與啟動點", "order": 1},
    {"id": "core",  "name": "核心", "description": "主要業務邏輯", "order": 2}
  ],
  "tour": [
    {"order": 1, "title": "從入口開始", "description": "先看 crud.py，了解一條指令怎麼進來",
     "nodes": ["pm/skills/pm-crud/scripts/crud.py", "pm/lib/ops.py"]}
  ]
}
```
- `layers`：3–7 層。`order` 是整數，**由左到右**：入口在左，被大家依賴的基礎在右，`test` 放最後。每個檔案只能在一層。沒有檔案的層會被丟掉。
- `tour`：5–10 步。每步 1–4 個檔案。有入口：從入口往下走（top-down）。沒有入口的函式庫：從 `level` 0 往上走（bottom-up）。不存在的檔案會被丟掉並警告。
- `project.description` 和 `project.howToStart` 必填（更新時可省略，沿用上次）。

## 2. 腳本產生的事實（只讀）
`facts.json` 的每個檔案：`path, module, package, lines, hash, status(new|changed|unchanged), needsAnalysis, docstring, entryHints, ioHints, branches, complexityHint, symbols{classes,functions,all}, imports[], externalModules, importedBy, fanIn, fanOut, level, inCycle, parseError`。
- `entryHints`：`main-guard`、`cli:argparse`、`framework:flask`、`http-route`、`uses-sys-argv`、`test`、`package-init`。
- `ioHints`：`db`、`network`、`subprocess`、`file-io`。
- `imports[].kind`：`internal`、`stdlib`、`third_party`、`unresolved-local`（名字像專案內的，但找不到檔案）、`unresolved-relative`。
- `imports[].resolution`：`relative`／`absolute`（確定）、`sibling`（同資料夾，腳本寫法）、`suffix`（後綴唯一比對，是猜測）。
- `level`：只算 import 時就會載入的依賴（不含函式內的 lazy、不含 `TYPE_CHECKING`）。0 = 基礎。
- 語法錯誤的檔案：`parseError` 有值、沒有符號與 import，但仍然會有節點，也要寫描述（說明檔案無法解析）。

## 3. 最終輸出：code-graph.json
```json
{
  "format": "code-graph/1",
  "project": {"name", "language": "python", "analyzedAt", "gitCommit", "fileCount",
              "importRoots", "description", "howToStart", "architecture"},
  "nodes": [{
    "id": "file:pm/lib/ops.py", "type": "file", "path", "name": "ops.py",
    "package": "pm/lib", "module": "pm.lib.ops", "lines", "hash",
    "role", "layer", "complexity", "summary", "tags",
    "howToRead": {"startAt", "readBefore": [], "keyPoints": [], "watchOut": []},
    "symbols": {"classes": [{"name","line","bases","methods","doc"}],
                "functions": [{"name","line","async","args","doc"}]},
    "entryHints", "ioHints", "externalModules",
    "fanIn", "fanOut", "level", "inCycle", "parseError"
  }],
  "edges": [{"source": "file:a.py", "target": "file:b.py", "type": "imports",
             "names": ["x"], "lines": [3], "lazy": false, "typeOnly": false,
             "resolution": "absolute"}],
  "layers": [{"id", "name", "description", "order", "nodeIds": []}],
  "tour": [{"order", "title", "description", "nodeIds": []}],
  "external": [{"name", "kind", "usedBy": ["file:..."]}],
  "cycles": [["file:a.py", "file:b.py"]],
  "entryCandidates": [{"id": "file:cli.py", "why": ["main-guard", "cli:argparse"]}]
}
```
- `source` imports `target`（箭頭從 source 指向 target）。同一對檔案只有一條邊，`names` 與 `lines` 已合併。
- `nodeIds`（layers、tour）由腳本產生，不會指到不存在的節點。

## 畫圖建議（給 Code Review）
- **欄**：`layers` 依 `order` 由左到右。**方塊**：每個 node 一個，寬鬆的圖以 `package` 分組。超過約 25 個檔案時，改成每個 `package` 一個方塊，邊合併計數。
- **邊**：實線 = `lazy:false` 且 `typeOnly:false`；虛線 = `lazy` 或 `typeOnly`；`resolution` 為 `sibling` 或 `suffix` 的邊加「？」或淡色，表示是猜的。
- **標記**：`entryCandidates` 的方塊加入口標記；`cycles` 裡的節點與邊用警示色；`complexity: complex` 加粗框。
- **方塊文字**：`name` + `summary` 的第一句；點開顯示 `howToRead`（`startAt`、`readBefore`、`keyPoints`）。
- **閱讀路線**：`tour` 的步驟可以做成編號或高亮的路徑。
- **Code Review**：比對 PR 變動的檔案與 `nodes[].path`，用 `edges` 找出被影響的方塊；新加的邊若不在圖裡，就是架構偏離的候選。
