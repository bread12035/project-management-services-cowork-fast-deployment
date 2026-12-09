---
name: pm-factory
description: Coding Factory 流程：需求輸入、grill-me、驗收標準、spec、review、Final Spec、Feature Map 與 Architecture、Job Card 與 Timeline，共 8 個步驟。說「開始 Step N」「Approve」「新增需求」「驗收標準」「review spec」時使用。
---

# pm-factory：Coding Factory 流程（Requirement Clarification）

一個需求（`R-1`…）依序走 8 個步驟；畫面上每個步驟一個方塊，**一開始都是「尚未完成」**，由使用者在聊天室說要開始哪一步。每個步驟都有**技能設定**（可選用哪些 skill），每一頁上方的進度圖（Step 1 – Step 8）會跟著 `.db` 即時變化。

| Step | 名稱 | 做什麼 | 預設技能 | 寫入 |
|---|---|---|---|---|
| 1 | 需求輸入 | 使用者的需求文字存成文件 | ryan-coding-skills | `cf_steps`、`01-requirement.md` |
| 2 | Grill-me | 一次一題訪談到沒有模糊地帶 | grill-me | `cf_qa`、`02-grill.md` |
| 3 | Acceptance Criteria | 用 `/set-acceptance-criteria` 產生功能面＋系統面 feature list（最多 20 條），逐條確認 | set-acceptance-criteria | `cf_criteria`、`03-acceptance.md`、`feature_list.json` |
| 4 | Spec | 整合需求＋grill 結果＋驗收標準 | ryan-coding-skills | `04-spec.md` |
| 5 | Review | 給建議、反覆修改，直到沒有待處理建議 | elephant-goldfish-doc-reviewer | `cf_reviews`、`05-review.md` |
| 6 | Final Spec | 產出最後一版；**Approve → 輸出到 Feature Map** | ryan-coding-skills | `06-final-spec.md`、`specs`（已核准） |
| 7 | Architecture ＋ Feature Map | 產生架構圖與 Feature Map；**Approve → 展開** | plan-system-design、diagram-design | `features`、`feature_edges`、`arch_*`、`cf_links` |
| 8 | Job Card ＋ Timeline | 展開成任務卡與時程 | ryan-coding-skills | `tasks`、`task_deps`、`feature_tasks`、`cf_links` |

文件都在 `specs/factory/<R-id>/`（內容以檔案為準，db 記路徑、hash、版本、狀態）。

## 兩種改法（每個步驟都一樣，兩條路都會改 `.db`）
1. **畫面 → 指令籃 → 貼到聊天室**：使用者在畫面上改，放進指令籃，複製貼給你。你用 `crud.py apply-batch` 套用（`factory.*` op 也在這條路上）。
2. **直接在聊天室說**：你用 `factory.py` 的命令（或 `factory.py parse "開始 Step 2"` 把文字捷徑解析成 op）寫入。

**每次寫入之後**：`python pm/skills/pm-view/scripts/build_view.py`，更新**同一個** artifact（slug 在 `pm/config.json` 的 `factory.artifact.slug`，做法見 `pm-view`），並回報：實際改了什麼、被跳過的衝突、`agent_todo`。

## 你每次要做的事
1. 使用者說「開始 Step N」→ `factory.py start --step N`。結果的 `agent_todo` 有該步驟的做法與要載入的技能（`load_skills`）。**只載入使用者為這一步選的技能**，不要一次全載。
2. 要素材先跑 `factory.py context --step N`（Step 4 會把需求、grill 結果、驗收標準整合好給你）。
3. 依 `references/step-protocol.md` 的規則做事，用對應命令寫回。**一次只做一步**；步驟順序由資料庫強制，前一步沒完成不能開始下一步。
4. 使用者在畫面上貼來的 `agent_todo.op = factory.step`（R 類）就是「請 Claude 做這一步」，照上面做。
5. 步驟 6、7 的 **Approve** 一定要由使用者按（或明說「Approve …」）；你不能自己 approve。

## 指令
```
python pm/skills/pm-factory/scripts/factory.py status [--req R-1]
python pm/skills/pm-factory/scripts/factory.py context --step 4
python pm/skills/pm-factory/scripts/factory.py req-add --title "…" | start|reopen|run|done --step N | skills --step N --set a,b
python pm/skills/pm-factory/scripts/factory.py save --step 1|4|6 [--text T | --file F | --from-spec] [--applies 1,2]
python pm/skills/pm-factory/scripts/factory.py ask|answer|skip | ac-add|ac-set|ac-confirm|ac-remove | review-add|review-set
python pm/skills/pm-factory/scripts/factory.py approve --gate spec|design
python pm/skills/pm-factory/scripts/factory.py map-set|arch-set|jobs-set --file F.json [--replace]
```
`--req` 省略時，只有一個進行中的需求就用它。

## 規則
- 技能設定放在 `cf_steps.skills`；可選的技能目錄在 `pm/config.json` 的 `factory.skill_catalog`，預設值在 `factory.step_skills`。
- 上游步驟的內容被修改（例如改了需求或回答），後面已完成的步驟會變成「需重做」（`stale`）；要照順序 `start` 重新做（前一步沒完成不能開始下一步），不能跳過。
- Step 5 反覆修改 spec 時，可以直接 `save --step 4 --applies <建議 id>`；Step 5 完成的條件是沒有「待處理」或「已採納但還沒寫進 spec」的建議。
- 這個資料夾的其他頁面（看板、時程、需求 DAG、系統架構…）顯示的是同一個 `.db`：Step 7 的 Feature Map 會出現在「需求 DAG」，Architecture 在「系統架構」，Step 8 的 Job Card 在「看板」與「時程」。
- 詳細的 JSON 格式（`map-set`／`arch-set`／`jobs-set`）見 `references/step-protocol.md`。
