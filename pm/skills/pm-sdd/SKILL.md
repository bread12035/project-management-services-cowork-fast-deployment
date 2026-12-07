---
name: pm-sdd
description: 用 grill-me 一次一題訪談需求，記錄答案與已決定／未決定，拆子需求寫回 DAG，產出 plan.md 與規格草稿。說「開始 SDD」「繼續 grill」時使用。
---

# pm-sdd：SDD 訪談（grill-me）

針對一個需求（feature）**一次只問一題**，追問到沒有模糊地帶，再把結果落成：決策紀錄、子需求提案、`plan.md` 與規格草稿。

## 流程
1. `sdd.start`（需求 id、可綁任務）→ 一個需求同時只有一個 active session。
2. 依階段注入技能（`pm/config.json` 的 `stage_skills`）：需求→grill-me、設計→plan-system-design、規格完成後→doc-reviewer、驗證→code-sanity-security-check。
3. 迴圈：`sdd.ask`（一題，可附選項）→ 使用者回答 → `sdd.answer`。回答之後立刻用 `sdd.item` 記 `decision`（已決定）或 `open`（未決），目標記 `goal`。
4. 發現需求太大就 `sdd.propose` 拆子需求（`temp_id`、`title`、`parents`）；使用者用 `sdd.proposal` 採用或不要。
5. 每回答 N 題（預設 3）重建畫面（`view.refresh`）。
6. 問完：`sdd.finish` → 採用的提案寫進 DAG（自動 commit）、`plan.md` 重新產生。

## 指令
```
python pm/skills/pm-sdd/scripts/sdd.py status | preview | render-plan
python pm/skills/pm-sdd/scripts/sdd.py start --feature F1-3 --task T-106
python pm/skills/pm-sdd/scripts/sdd.py ask --session ID --question "…" [--options a,b]
python pm/skills/pm-sdd/scripts/sdd.py answer --session ID --seq 4 --answer "…"
python pm/skills/pm-sdd/scripts/sdd.py item|propose|proposal|stage|finish ...
```

## 規則
- **一次一題**；不要把兩個問題擠在同一題。問題要附你的建議答案與理由，使用者可以直接採用。
- `plan.md` 由資料庫渲染；手改會被 `meta.plan_hash` 偵測並警告，不會被默默覆蓋。
- 開始前先讀最新 approved 的 `domain/` 知識當背景。
- 問答流程細節見 `references/grill-protocol.md`。
