---
name: "plan-system-design"
description: "規劃系統設計與重構時套用的 coding style 與情境對照：深模組、seam、鎖、快取、單一真實來源、Outbox、Saga、排程、AuthN/AuthZ。設計模組、規劃架構、重構或 review 架構時使用。"
---

# plan-system-design：系統設計與 coding style 慣例

來源：Matt Pocock 的 codebase-design / domain-modeling / improve-codebase-architecture，pstack 的 principle-* 系列，obra/superpowers 的 YAGNI/DRY。以下是濃縮後的版本，用自己的話寫。「設計階段：情境對照」取自 project「system design & coding style」的學習筆記。「Case study 參考」取自同一個 project 的 GG 3C 回收服務案例。專案若有 CODING_STANDARDS.md 或 CLAUDE.md，以專案為準。

## 詞彙（用字要一致）

- **Module**：任何有介面與實作的東西（函式、類別、套件皆可）。
- **Interface**：呼叫者要知道的一切，含型別、不變條件、順序限制、錯誤模式、設定、效能特性。
- **Depth**：單位介面所換到的行為量。小介面藏大量行為叫深，介面幾乎和實作一樣複雜叫淺。
- **Seam**：不改該處程式就能改變行為的地方，也就是模組介面所在位置。
- **Adapter**：在 seam 上滿足介面的具體實作。
- **Leverage / Locality**：深模組給呼叫者的槓桿，給維護者的集中度（改一處、修一處）。

## 原則

1. **做深模組**。刪除測試：想像刪掉它，複雜度消失就是純轉手，複雜度散到 N 個呼叫端才算有價值。
2. **介面就是測試面**。想測介面「後面」的東西，通常是模組切錯了。
3. **一個 adapter 是假想的 seam，兩個才是真的**。沒有東西會變動就別開 seam。
4. **可測性**：依賴從外面傳入、回傳結果而不是產生副作用、表面積小。
5. **先命名資料形狀**，用結構（狀態機、查表、reducer、正確的集合型別）取代散落各處的條件式。
6. **邊界驗證，內部信任型別**。外部資料在邊界解析一次。型別讓非法狀態無法表示。
7. **刪減優先**。先刪死重量再加東西，用最小改動解決問題。新需求要像一開始就在設計裡，不要貼補丁。
8. **降低讀者負擔**：數層數與隱藏狀態，收掉只有一個呼叫者的包裝，縮小可變範圍。
9. **YAGNI、DRY**。不為假想需求加參數、掛鉤、抽象。
10. **操作要冪等**，能承受當機與重試。
11. **換 API 就遷移呼叫端並同時刪舊的**，不留兩套。
12. **共用詞彙**：GLOSSARY.md 的詞，變數、函式、檔名都照用。

## 設計階段：情境對照（先問問題，再選手法）

設計時逐題問下面的問題。答案是「是」才引入對應手法，是「否」就不加（YAGNI）。每個手法都有代價。「要配的細節」欄是漏掉就會出事的部分。

### 1. 多個寫入者：鎖與版本

| 情境訊號 | 手法 | 要配的細節 |
|---|---|---|
| 衝突多，或重做很貴（LLM 呼叫、載入大 parquet） | 悲觀鎖，或 Single Writer Queue | 鎖要有過期時間（lease）。等待要有上限。拿到鎖後再檢查一次（double-check）。per-key lock 的 lock dict 另需一把 guard lock |
| 衝突少，重做便宜 | 樂觀鎖 OCC / CAS：`UPDATE ... WHERE version = ?` | 失敗就重讀重試，重試有上限。GCS 用 `ifGenerationMatch`。比 input version，不比 event 時間。比較用 `>=`，順便去重 |
| 讀多寫少 | Read-Write Lock，或樂觀鎖 | 無 |
| 鎖過期後，慢的 worker 仍可能寫入 | 最後一道檢查放在儲存端（version、generation、fencing token） | lock + lease 擋不住慢的 worker |
| 一次要改多個 object | Postgres transaction，或 Release + Pointer | GCS 只保證單一 object 原子 |
| 兩個事件各改一部分欄位 | read-modify-write 合併 | 直接丟掉舊的會遺失資料 |

### 2. 事件、重送與跨服務流程

| 情境訊號 | 手法 | 要配的細節 |
|---|---|---|
| 改資料和發事件要一起成功 | Transactional Outbox（同一個 transaction） | relay 是 at-least-once。只在狀態真的變了才寫事件 |
| 訊息可能重送（Pub/Sub、outbox、retry、webhook） | Idempotent consumer：`event_id` 主鍵衝突就是重複 | 「已處理」紀錄與副作用放同一個 transaction。寄信、扣款要記 event ID，記錄本身要原子 |
| worker 領工作後可能當機 | Lease + Reaper（過期放回） | 重投一定發生，所以必須配 idempotent consumer。`attempts` 超過上限 → dead letter → 通知人 |
| 跨服務沒有分散式交易 | Saga + 補償動作 | 補償是新的業務動作（退款，不是撤銷）。每步帶 idempotency key。Saga 狀態存 DB。補償也失敗 → dead letter + escalation |
| 失敗後要重試 | 重試 + exponential backoff | 先重試，用盡才補償或升級。不要一失敗就回滾 |
| 選訊息系統 | Pub/Sub（託管、免維運、內建 dead letter）或 NATS JetStream（輕量、低延遲、自己維運） | 同一個 subscription 的多個 listener 是分工。要各收一份就建多個 subscription。filter 建立後不能改 |

### 3. 單一真實來源與發布

| 情境訊號 | 手法 | 要配的細節 |
|---|---|---|
| 同一份資料可能存在兩處，且有人會編輯 | SSOT：只有一處可改，下游單向產生 | 不一致以 SSOT 為準。下游可重建。人不能直接改下游。下游不回寫 SSOT |
| 一組檔案要整組生效，不能半新半舊 | Immutable Release + Pointer | 先寫完整組，再切 pointer。Release 不刪，rollback = 指回舊的。manifest 帶 checksum。發布前整組驗證，失敗就整個中止 |
| 原始資料不能直接用，又要能重跑 | Medallion（bronze / silver / gold）、ELT | bronze 不改。gold 是業務層，不是 golden eval。SSOT 回答「聽誰的」，Medallion 回答「怎麼變乾淨」 |
| 批次寫入，下游不能讀到半批 | completion marker / watermark | 用事件取代猜測的時間緩衝 |
| 要查歷史，也要查最新值 | Event log（只追加）+ current state（由它算出） | 查某個時間點的狀態，兩邊都要加時間條件 |

### 4. Cache

先問三題：能容忍多舊？誰負責刪？放在哪一層？

| 情境訊號 | 手法 | 要配的細節 |
|---|---|---|
| 讀多寫少，重查或重算很貴 | cache + TTL | TTL 依能容忍的舊度設定（價格幾秒，說明文字幾小時）。TTL 解決過期，不解決容量 |
| DB 更新後 | 先寫 DB，再刪 cache。不要更新 cache | 更新 cache 會因順序亂掉而留下舊值。刪除失敗時，TTL 是安全網 |
| 每個 pod 各有一份 memory cache | Pub/Sub 廣播刪除 | Pub/Sub 不保存訊息，斷線期間的漏網靠 TTL 補 |
| 刪除可能失敗，或通知可能丟失 | retry + Outbox | 保證「一定會再刪一次」 |
| 熱門 key 過期（cache stampede） | 請求合併（single-flight） | 鎖有過期時間。等待有上限。拿到鎖後再看一次 cache |
| 一直查不存在的資料（cache penetration） | `NOT_FOUND` + 短 TTL，再加 Bloom filter | 新增資料要加進 filter，並刪掉 `NOT_FOUND`。漏加進 filter 是最嚴重的錯 |
| cache 放哪一層 | browser、CDN、gateway、service memory、Redis | 越靠近使用者越快，也越難刪。靠近使用者的層用短 TTL 或版本化網址 |
| 多 thread 共用一份 DataFrame | single-flight 載入。快取物件唯讀。一次性處理用 FIFO + TTL，反覆讀用 LRU | 要改資料就 filter 成新物件。`functools.lru_cache` 不提供 single-flight。資料夾會新增檔案時，把檔案清單（名稱、大小、mtime）放進 key |
| 專案筆記標為「尚未討論」 | cache avalanche（TTL 加隨機值）、讀請求把舊值寫回 cache 的競態、解鎖前確認鎖是自己的 | 設計到這些時，要先補學，不要憑印象寫 |

### 5. 時間、排程與監控

| 情境訊號 | 手法 | 要配的細節 |
|---|---|---|
| 事件有 deadline，要準時又不空轉 | Scanner / Executor 分開 + min-heap | Scanner 讓排程表保持新鮮。Executor 睡到下一個 deadline。觸發前重讀一次排程。規模到百萬級才換 Timing Wheel |
| 先暫占、再確認（座位、庫存、訂位） | Hold + TTL + Reaper | 付款與到期兩邊都用條件寫入（`hold_id`、`hold_until > now`），誰先到都不會超賣 |
| 沉默失敗（資料遲到、來源被擋） | Freshness watchdog | 「marker 不在」才算遲到。evaluator 先濾掉維護窗口，降低誤報 |
| 開賣瞬間流量暴增 | Virtual Waiting Room（先排隊限流，再進 CAS） | 專案筆記只列為下一步，尚未展開 |
| 抓外部網頁資料 | 分層：官方 API → web fetch → 爬蟲服務 → browser agent | 由便宜到貴。被擋就停，轉成人處理，不繞過。記下每筆資料用了哪一層 |

### 6. 邊界、安全與交接

| 情境訊號 | 手法 | 要配的細節 |
|---|---|---|
| 登入與授權 | 密碼只交給身分服務。BFF 或 Gateway 驗 token（AuthN），後端與 DB 各自授權（AuthZ） | 祕密只留後端。瀏覽器只拿 HttpOnly cookie。檢查 `iss`、`aud`、`exp`。不原封不動轉發使用者的 token。簽章不是加密 |
| 多種消費者（BI、App、agent）共用資料 | stateless Gateway 統一入口 | 低併發不加狀態層。BI 工具不直連 DB |
| 跨邊界交接（on-prem 與 GCP） | 邊界只留一個 Adapter 出入口。先落地（如 GCS），再交接 | 失敗時檔案還在，可重送。Raw 不改，Stage 可重做。每段只做一件事。與對方對齊時，分清「實際規格」與「推斷」 |
| 流量路徑 | DNS 只回答位置，不在資料路徑上 | 兩邊各有自己的 DNS 時，確認轉發規則 |

### 7. AI 與資料存取

| 情境訊號 | 手法 | 要配的細節 |
|---|---|---|
| 資料量大，要給 LLM 用 | pass by reference：放進 SQLite 或 pandas，讓 agent 用 SQL 查 | 不整包塞進 context |
| LLM 的輸出會影響決策 | generator / evaluator 分離 + human-in-the-loop | 改規則先跑 golden dataset。固定案例至少三條路徑：全成功、中途失敗、補償失敗 |
| 能用公式算的事 | 確定性公式（如排程間隔、SM-2） | LLM 只做判斷，不做算術或排程 |
| 選檢索方法 | 看關係何時建：寫入時（LightRAG、wiki）、查詢時（SAG）、離線批次（dreaming）、不建（傳統 RAG） | 問題常要綜合多份文件，才值得建 wiki 或摘要層。單一文件查找，搜尋加 rerank 就夠 |
| 記憶要分類 | Fact 放 structural DB（新值取代舊值）。Understanding 放 vector 或 SAG（新舊合併） | 分類不確定，先放 Understanding 並留原文 |
| 摘要分層 L0 / L1 / L2 | 先用 L0 搜尋、L1 rerank，答案一律根據 L2 | 摘要不比原文長。定期用原文校對摘要 |
| 多個程序寫同一份記憶 | 一個來源對應一列或一頁 | 同一列多人寫會互相覆蓋 |
| 預設資料庫 | Postgres 當單一樞紐（jsonb、pgvector、`SKIP LOCKED` queue、pg_cron） | 量小時不另養 Redis、Kafka、向量 DB。量大到撐不住才拆 |

### 常見組合

- 準時發布，且可退回：Scanner / Executor + Release / Pointer + Saga
- 事件可靠送達：Outbox + Idempotent consumer + Lease / Reaper
- 搶有限資源：CAS + Hold TTL + Reaper + Outbox
- 資料遲到監控：min-heap + completion marker + evaluator + golden dataset

### 設計檢查問題（逐題問）

1. 真實來源是誰？有沒有第二個可以被改的地方？
2. 同一時間有幾個寫入者？重做貴不貴？
3. 訊息或請求會不會重送？重送一次會怎樣？
4. 「改資料」和「通知別人」是不是同一件事？
5. 流程做到一半失敗，要退回哪裡？誰收尾？
6. 讀到的資料可以多舊？誰負責讓它變新？
7. 失敗時沒有訊號，誰會發現？
8. 哪一步一定要原子？跨 object、跨服務的地方有沒有 transaction？
9. 現在的規模需要這個手法嗎？不需要就不加。
10. 怎麼驗證？列出固定案例（golden cases）。
11. 哪些設計決定能寫成機器檢查的規則？見下一節。

### 設計決定 → lint 規則（Python）

設計時，每個手法都問：它的「要配的細節」裡，有沒有只看幾行程式碼就能判斷對錯的？有就列為「不變條件」，寫進 plan.md 的 `## 設計`。只挑關鍵的 2 到 3 條。這裡不決定用哪個工具：預設 Ruff，Ruff 表達不了才用 Semgrep，由 ryan-coding-skills 階段 3 的〈Lint 工具選擇〉定案。規則本身在階段 3 才寫。

| 設計手法 | 不變條件 | 建議工具（Ruff 優先，最終由階段 3 決定） |
|---|---|---|
| GCS 樂觀鎖 | 寫入要帶 `if_generation_match` | Semgrep |
| 鎖、重試、外部呼叫 | `acquire()` 與 HTTP 呼叫要有 `timeout` | HTTP 呼叫：Ruff `S113`（用 `ruff rule` 確認）；`acquire()` 等其他呼叫：Semgrep |
| 登入與授權 | `jwt.decode()` 要帶 `audience` 與 `issuer`，不關閉驗證 | Semgrep |
| Transactional Outbox | 只有 relay 模組能直接發布事件 | Semgrep（用 `paths.exclude` 排除 relay 檔） |
| 換 API 就刪舊的 | 禁止 import 舊模組 | Ruff `TID251`（banned-api） |
| Seam（domain 不綁 infra） | domain 不能 import infra | import-linter；沒用 import-linter 時，才用 Semgrep（用 `paths.include` 限定 domain 目錄，比對 import infra 模組） |

做法：

- 選了 Semgrep 時，自訂規則放 `lint/semgrep/<id>.yaml`，旁邊放同名 `.py` 範例。用 `# ruleid:` 標違規、`# ok:` 標合規，再用 `semgrep --test lint/semgrep/` 驗規則本身。
- 錯誤訊息要寫明怎麼修。
- 基本錯誤（print、裸 except、吞例外）先用 Ruff 規則處理（例如 `T20`、`E722`、`S110`，用 `ruff rule` 確認），Ruff 擋不住的才用 Semgrep。可參考 `code-sanity-security-check` 的 anti-pattern 清單。
- 要看業務情境才能判斷的（該用哪種鎖、SSOT 是誰），不寫成規則，靠設計審查與測試。

## Case study 參考

用法：新題目長得像下面的案例時，先看對應的設計鏈與踩過的坑。它不是模板。先逐題問上面的「設計檢查問題」，答案是「是」才引入手法。

### GG（Going Green）3C 回收服務

題目：回收手機等電子設備。流程是估價、會計出價、客戶寄出、收貨檢查、付款、轉售或回收。付款與處置要可靠、可稽查、transactional。規模小，只用一個 Postgres。

**設計鏈：每一步先有問題，再有決定**

| # | 要解決的問題 | 決定 | 對應章節 |
|---|---|---|---|
| 1 | 多個模組處理同一張單，沒有人知道到哪一步 | State machine。每個狀態只有一個模組能寫 | 原則 5 |
| 2 | 付款時機：先付還是先收貨 | 檢查後付款。因此新增 Inspection 模組，原本沒有人負責收貨 | 設計檢查問題 5 |
| 3 | 測試時不想真的扣款，也不想真的等時間 | Seam。`FakePaymentGateway`、`FakeClock`。Semgrep 禁止 domain import infra | 原則 2、3 |
| 4 | 誰來推進狀態 | 自動步驟用 worker pool。估價用 sync。人工步驟不用 worker。partition by key 目前用不到 | §1 |
| 5 | 兩個 worker 搶同一張單 | CAS：`UPDATE ... WHERE status = <舊狀態>`。狀態欄位本身就是 version token | §1 |
| 6 | 外部付款 API 很慢，不能在持有 DB 鎖時呼叫 | 中間狀態 `PAYING` + lease + reaper。`payment_key` 在第一次領單時產生，存進 DB，重試時重用 | §1、§2 |
| 7 | 慢的 worker 在被接手後，仍然寫入狀態 | `attempts` 當 fencing token。完成的 CAS 要帶它，影響 0 列就停手 | §1 |
| 8 | Reaper 不知道要放回哪個狀態（來源狀態有兩個） | 領單時記下 `claimed_from`。備案：新增共同狀態 `PAYABLE` | §2 |
| 9 | 交接點用 API 還是 event | 三個問題：要馬上拿到答案嗎？對方掛了可以晚點嗎？多個模組要知道嗎？估價用 API，人工審核與付款用 event | §2 |
| 10 | event 要不要 outbox | 共用同一個 Postgres：「狀態即事件」，接收端自己查狀態，不需要 outbox。通知客戶：訊息事件，要 outbox | §2 |
| 11 | 改狀態與發事件是兩個系統（dual write） | Transactional outbox。先發送再標記 `sent_at`，所以是 at-least-once。CAS 影響 1 列才寫事件 | §2 |
| 12 | 事件會重複送達 | `processed_events`，主鍵 `(consumer, event_id)`，與處理動作同一個 transaction | §2 |
| 13 | 稽查要知道誰、何時、為什麼 | 只能追加的 audit 表，由 DB trigger 寫入。記 `writer`（DB 身份）與 `actor`（真人或服務）。缺 `actor` 就拒絕 | 原則 10 |
| 14 | 狀態存哪種資料庫 | Postgres + `jsonb`。設計依賴 CAS、同一個 transaction、唯一鍵、`SKIP LOCKED` | §7 |
| 15 | 權限 | 授權檢查 = 角色 + 範圍 + 目前狀態。每個服務一個 service account，最小權限。事件只帶事實，不帶權限 | §6 |
| 16 | 檢查後價格不符，沒有狀態能表示 | 例外是狀態機的支線：`MISMATCH` → `REOFFERED` → `REACCEPTED` 或 `REJECTED` → `RETURNING` → `RETURNED`。每個狀態都有出口 | 設計檢查問題 5 |
| 17 | 轉換規則散在程式碼 | `order_transitions` 表放在 DB，trigger 每次更新前檢查，只有 migration 能改。這是 SSOT | §3 |
| 18 | 模組要不要同一個 pod | 程式碼邊界與部署邊界分開。三個問題決定是否分 pod：負載是否不同、故障會不會拖累別人、DB 權限是否不同。不拆 DB。沒有需求就不在模組間加網路介面 | 原則 3、9 |

**討論中踩過的坑（設計時主動檢查）**

- CAS 只比 `status`，慢的 worker 仍可覆寫。完成的 CAS 要多帶 `attempts`。
- Reaper 回收時不知道放回哪個狀態。要在領單時記下來源狀態。
- `processed_events` 主鍵只有 `event_id`，同一事件的多個接收者會互相誤判為已處理。要用 `(consumer, event_id)`。
- audit 由應用程式寫，可能忘記、可能被繞過。改由 trigger 寫。
- `set_config('app.actor', ..., true)` 的最後一個參數要是 `true`（只在這個 transaction 有效）。否則連線池會把上一個人的身份記到下一個請求。
- 「事件放在 queue 不會丟」不完整。要同時有三件事：持久佇列、outbox、idempotent consumer。
- 把「會計審核」和「付款」當成同一個交接點。兩者理由不同：前者是人工要等，後者是動作可以晚點做。要分開判斷。
- outbox 先標記再發送，當機會讓事件永遠丟失。先發送再標記，當機只會重複，而重複可以去重。

**套用到新題目時的檢查**

- 先列出狀態與每個狀態的唯一寫入者，再談並行模型。
- 每個有外部副作用的步驟，都要有：idempotency key、中間狀態、當機後如何確認結果（對帳）。
- 每個例外，都要有新狀態、唯一寫入者、權限列、出口。
- 權限表與轉換表是同一張表的兩個面向，一起設計。
- 先分程式碼邊界，再分部署邊界。先不拆資料庫。

**這個案例的限制（引用時要說明）**

- 權限表、服務身份表、轉換表的內容都是草稿。
- 「狀態即事件」的前提是所有模組共用同一個 Postgres。拆成獨立服務與獨立資料庫時，要改成訊息事件。
- audit 的 `actor` 只和應用程式一樣可信。`writer` 才是 DB 保證的。
- 尚未討論：時間造成的例外（客戶太久沒回應、逾期沒寄出）、客戶中途取消、估價模組內部、卡單偵測、持久佇列選型、資料保留。

**完整筆記**（project「system design & coding style」，檔名都以 `case-study-3c-recycling-service-` 開頭）

- `system-design-catalog`：所有設計項目的總表
- `workflow-to-module-and-state`：模組、狀態機、狀態所有權、seam
- `sequential-vs-worker-pool`：CAS、lease、reaper、fencing token
- `event-vs-api`、`transactional-outbox-two-infra-update-at-the-same-time`
- `audit-log`、`db-selection`、`authn-authz`、`exception-handling`
- `database-schema-design`：五張表與轉換表

## 文字與註解

回覆用短句。註解只寫「為什麼」，不寫「這段在做什麼」。測試或腳本裡不要寫階段旁白。

## 定期掃描

每隔幾天，或大改之前，掃一次 codebase：列出淺模組與可深化的候選，各附一句理由與預期的槓桿，請使用者選一個，再用一次一個問題的訪談方式討論介面。