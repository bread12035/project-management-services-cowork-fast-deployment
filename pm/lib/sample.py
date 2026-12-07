"""範例資料（附錄 B）。只給 init_db.py --sample 使用：唯一允許直接寫入資料的地方，且只用在剛建立的空資料庫（rev=0）。
所有內容都是「範例資料」。"""
import json

import common
import dagcore

T = "2026-"


def d(md):
    return T + md.replace("/", "-")


TASKS = [
    # id, stage, title, owner, skill, spec, deps, start, end, status, pct
    ("T-101", "需求", "需求訪談 (grill) 產出 plan.md", "你 + Claude", None, None, [], "11/24", "11/26", "done", 100),
    ("T-102", "需求", "OpenSpec：通知 API 規格", "你 + Claude", None, "notify-api", ["T-101"], "11/27", "12/02", "done", 100),
    ("T-103", "設計", "系統設計：Outbox 與事件匯流排", "Claude", "plan-system-design", None, ["T-102"], "12/03", "12/09", "review", 80),
    ("T-104", "開發", "SQLite schema 與遷移", "你", None, "notify-api", ["T-102"], "12/04", "12/11", "doing", 50),
    ("T-105", "開發", "通知發送模組", "Claude", None, "notify-api", ["T-102"], "12/04", "12/17", "doing", 25),
    ("T-106", "開發", "重試與冪等處理", "Claude", None, "notify-retry", ["T-104"], "12/14", "12/18", "todo", 0),
    ("T-107", "Refactor", "拆分舊的 NotifyManager", "Claude", "plan-system-design", "refactor-notify", ["T-103"], "12/17", "12/24", "todo", 0),
    ("T-108", "測試", "單元測試與需求涵蓋率", "Claude", None, None, ["T-105"], "12/18", "12/24", "todo", 0),
    ("T-109", "驗證", "Semgrep 掃描與 security review", "Claude", "code-sanity-security-check", None, ["T-105"], "12/22", "12/25", "backlog", 0),
    ("T-110", "驗證", "驗證報告 verification.md", "你", None, None, ["T-109"], "12/28", "12/31", "backlog", 0),
]

FEATURES = [  # id, title, status, spec, summary
    ("F1", "通知發送", "doing", None, "訂單狀態改變時，把通知送到使用者指定的管道。"),
    ("F2", "訂單事件匯流排", "doing", None, "訂單與通知需同一交易寫入，再發布事件。"),
    ("F3", "通知範本", "todo", None, "通知內容的範本與變數。"),
    ("F1-1", "Email 管道", "done", "notify-api", "經公司 SMTP Relay 寄出。"),
    ("F1-2", "Slack 管道", "doing", None, "單獨追蹤 Slack 的限流與重送。"),
    ("F2-1", "Outbox 寫入", "review", None, "訂單與 outbox 在同一個資料庫交易寫入。"),
    ("F3-1", "多語系", "todo", None, None),
    ("F1-2-1", "Slack 頻道路由", "draft", None, "從 grill 訪談第 3 題拆出。"),
    ("F1-3", "重試與冪等", "draft", "notify-retry", "送失敗最多重送 3 次，用 notification_id 去重，重試不會重複寄出。"),
    ("F2-2", "事件重播", "todo", None, None),
    ("F4", "監控與告警", "todo", None, None),
]
EDGES = [("F1", "F1-1"), ("F1", "F1-2"), ("F2", "F2-1"), ("F3", "F3-1"), ("F1-2", "F1-2-1"), ("F2-1", "F2-2"),
         ("F1-1", "F1-3"), ("F1-2", "F1-3"), ("F2-1", "F1-3"), ("F1-3", "F4"), ("F2-2", "F4")]
FEATURE_TASKS = [("F1-2", "T-105"), ("F2-1", "T-103"), ("F2-1", "T-104"), ("F1-3", "T-106")]

# commit, 日期, 標題, 備註, 新增節點, 新增邊, tag, 誰
COMMITS = [
    ("C-1", "11/26", "F1 通知發送 · grill 訪談後建立", "根需求，來源 plan.md", ["F1"], [], None, "你 + Claude"),
    ("C-2", "11/27", "F1-1 Email 管道 · 規格核准", "規格 notify-api 核准", ["F1-1"], [("F1", "F1-1")], "v0.1", "你 + Claude"),
    ("C-3", "11/30", "F1-2 Slack 管道 · 從 F1 分出", "單獨追蹤 Slack 的限流與重送", ["F1-2"], [("F1", "F1-2")], None, "你"),
    ("C-4", "12/01", "F2 訂單事件匯流排 · 新增", "訂單與通知需同一交易寫入", ["F2"], [], None, "你"),
    ("C-5", "12/02", "F1-2-1 Slack 頻道路由 · 新增", "從 grill 訪談第 3 題拆出", ["F1-2-1"], [("F1-2", "F1-2-1")], None, "Claude"),
    ("C-6", "12/03", "F1-3 重試與冪等 · 新增", "依賴 F1-1、F1-2", ["F1-3"], [("F1-1", "F1-3"), ("F1-2", "F1-3")], "v0.2", "你"),
    ("C-7", "12/04", "F2-1 Outbox 寫入、F2-2 事件重播 · 新增", "任務 T-103 進入 Review", ["F2-1", "F2-2"],
     [("F2", "F2-1"), ("F2-1", "F2-2")], None, "Claude"),
    ("C-8", "12/05", "新增 F3、F3-1、F4；F1-3 新增前置 F2-1", "+3 節點 · +4 依賴", ["F3", "F3-1", "F4"],
     [("F3", "F3-1"), ("F2-1", "F1-3"), ("F1-3", "F4"), ("F2-2", "F4")], "v0.3", "Claude + 你"),
]

ADVICE = [
    ("T-103", None, "Outbox 模式：訂單與通知在同一個交易寫入，避免訂單成功但通知漏送。"),
    ("T-106", "notify-retry", "冪等鍵：每則通知帶 notification_id，重試時用它去重，才不會重複寄出。"),
    ("T-107", "refactor-notify", "深模組：對外只留 send()，把各通道的細節藏在模組內，之後換通道不影響呼叫端。"),
]

ARCH_NODES = [  # id, name, descr, kind, col, y(center), infra
    ("1", "Order API", "自建 · 下單", "self", 0, 110, None),
    ("2", "Outbox 表", "自建 · 同交易寫入", "self", 0, 240, None),
    ("3", "Outbox Relay", "自建 · 輪詢發布", "self", 0, 370, None),
    ("4", "內部 MQ", "公司 · 事件匯流", "infra", 1, 370, "mq"),
    ("5", "Notify Worker", "自建 · 消費與發送", "self", 2, 370, None),
    ("6", "Retry 表", "自建 · 失敗重送", "self", 2, 520, None),
    ("7", "監控平台", "公司 · 指標與告警", "infra", 2, 220, "monitor"),
    ("8", "SMTP Relay", "公司 · 寄信", "infra", 3, 290, "smtp"),
    ("9", "Slack Gateway", "公司 · 轉發 Slack", "infra", 3, 450, "slack-gw"),
    ("10", "Email 收件者", "外部", "external", 4, 290, None),
    ("11", "Slack 工作區", "外部", "external", 4, 450, None),
]
ARCH_EDGES = [("1", "2", "同交易", "solid"), ("2", "3", "輪詢", "solid"), ("3", "4", "發布", "solid"),
              ("4", "5", "消費", "solid"), ("5", "8", None, "solid"), ("5", "9", None, "solid"),
              ("8", "10", "寄出", "solid"), ("9", "11", "送出", "solid"), ("5", "7", "指標", "solid"),
              ("5", "6", "失敗", "dashed"), ("6", "5", "重送 ≤3 次", "dashed")]
INFRA = [  # id, name, provider, version, updated_on
    ("mq", "內部 MQ", "平台組", "v3.1", "2026-11-10"),
    ("slack-gw", "Slack Gateway", "平台組", "v1.4", "2026-11-05"),
    ("smtp", "SMTP Relay", "資訊組", "v2.0", "2026-11-18"),
    ("vault", "Secret Vault", "資安組", "v5", "2026-10-30"),
    ("monitor", "監控平台", "SRE", "v4.1", "2026-11-22"),
]
ASSESS = [
    ("F1-3", "ok_optimize", ["5", "6"], ["mq"],
     "內部 MQ 目前沒有延遲訊息，所以自建 retry 表，與 SDD 的決定一致。MQ v3.2 已新增延遲訊息，可再評估是否改用。"),
    ("F2-1", "ok", ["1", "2", "3"], [], "訂單與 outbox 在同一個資料庫交易寫入，現有資料庫即可支援。"),
    ("F1-2", "adjust", ["9"], ["slack-gw"], "Gateway 從 v1.4 升到 v2.0，token 取得流程不同，Worker 要跟著改。"),
    ("F4", "gap", ["7"], ["monitor"], "指標需用平台要求的格式輸出；告警規則要向 SRE 申請，目前沒有人負責。"),
]

NOTES = [  # 檔名, 標題, 日, source_kind, source_ref, counts, status
    ("2026-12-07-outbox.md", "Outbox 與事件匯流排的取捨", "2026-12-07", "task", "T-103", {"decision": 2, "concept": 1}, "pending"),
    ("2026-12-06-idempotency.md", "冪等鍵 notification_id", "2026-12-06", "folder", "working folder 對話", {"decision": 1, "concept": 2}, "merged"),
    ("2026-12-05-sqlite-migration.md", "SQLite 遷移踩坑", "2026-12-05", "folder", "working folder 對話", {"lesson": 2}, "pending"),
    ("2026-12-04-slack-rate-limit.md", "Slack 通道限流", "2026-12-04", "task", "T-105", {"concept": 1, "fact": 3}, "pending"),
    ("2026-12-03-retry-limit.md", "重試上限的決定", "2026-12-03", "sdd", "sdd-2026-12-07-a", {"decision": 1}, "merged"),
]
WIKI = [("idempotency", "冪等處理"), ("retry-policy", "重試策略"), ("notification-api", "通知 API"),
        ("email-channel", "Email 管道"), ("slack-channel", "Slack 管道"), ("order-events", "訂單事件"),
        ("sqlite-migration", "SQLite 遷移"), ("monitoring", "監控與告警"), ("glossary", "名詞表")]


def load(cx):
    root = common.root()
    cx.execute("BEGIN IMMEDIATE")
    # ---- specs 先放（任務要參照）；hash 在最後依檔案內容補 ----
    for sid, kind, status, path in [("plan", "plan", "draft", "specs/plan.md"),
                                    ("notify-api", "openspec", "active", "specs/openspec/notify-api/spec.md"),
                                    ("notify-retry", "openspec", "draft", "specs/openspec/notify-retry/spec.md"),
                                    ("refactor-notify", "openspec", "draft", "specs/openspec/refactor-notify/spec.md")]:
        cx.execute("INSERT INTO specs(id, kind, path, status, version) VALUES (?,?,?,?,1)", (sid, kind, path, status))
    for tid, stage, title, owner, skill, spec, deps, s, e, status, pct in TASKS:
        cx.execute("INSERT INTO tasks(id, title, stage, status, owner, skill, spec_id, start_date, end_date, pct) VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (tid, title, stage, status, owner, skill, spec, d(s), d(e), pct))
    for tid, *_rest in TASKS:
        for dep in _rest[5]:
            cx.execute("INSERT INTO task_deps(task_id, depends_on) VALUES (?,?)", (tid, dep))
    cx.execute("UPDATE tasks SET approval='pending', approval_at='2026-12-05' WHERE id='T-103'")
    cx.execute("UPDATE tasks SET handoff_to='同事 A', handoff_state='pending' WHERE id='T-105'")
    for tid, spec, body in ADVICE:
        cx.execute("INSERT INTO design_advice(task_id, spec_id, body, source_skill, approved) VALUES (?,?,?,?,0)",
                   (tid, spec, body, "plan-system-design"))
    # ---- DAG ----
    for fid, title, status, spec, summ in FEATURES:
        cx.execute("INSERT INTO features(id, title, summary, status, spec_id, created_by) VALUES (?,?,?,?,?,?)",
                   (fid, title, summ, status, spec, "sample"))
    for s, e in EDGES:
        cx.execute("INSERT INTO feature_edges(src, dst) VALUES (?,?)", (s, e))
    for f, t in FEATURE_TASKS:
        cx.execute("INSERT INTO feature_tasks(feature_id, task_id) VALUES (?,?)", (f, t))
    final = {f[0]: f for f in FEATURES}
    nodes, edges, parent = {}, [], None
    for cid, day, title, note, new_nodes, new_edges, tag, who in COMMITS:
        for n in new_nodes:
            nodes[n] = final[n]
        edges += [list(e) for e in new_edges]
        snap = {"features": [{"id": n, "title": final[n][1], "status": final[n][2], "spec_id": final[n][3]} for n in nodes],
                "edges": list(edges)}
        cx.execute("INSERT INTO dag_commits(id, parent, title, note, who, tag, snapshot, snapshot_hash, at) VALUES (?,?,?,?,?,?,?,?,?)",
                   (cid, parent, title, note, who, tag, dagcore.canonical(snap), dagcore.snapshot_hash(snap), d(day) + " 10:00:00"))
        parent = cid
    # ---- SDD ----
    sid = "sdd-2026-12-07-a"
    cx.execute("INSERT INTO sdd_sessions(id, feature_id, task_id, status, stage, workdir, runner, q_total, started_at) "
               "VALUES (?,?,?,?,?,?,?,?,?)", (sid, "F1-3", "T-106", "active", "requirement", "~/work/order-notify", "cowork", 9, "2026-12-07 09:30:00"))
    for sk, inj, ph in [("grill-me", 1, "需求階段"), ("ryan-coding-skills", 1, "需求到開發"), ("plan-system-design", 1, "設計階段"),
                        ("elephant-goldfish-doc-reviewer", 0, "規格完成後"), ("code-sanity-security-check", 0, "驗證階段")]:
        cx.execute("INSERT INTO sdd_skills(session_id, skill, injected, phase) VALUES (?,?,?,?)", (sid, sk, inj, ph))
    qs = [(1, "重送時，怎麼確保同一則通知不會重複寄出？", None, "每則通知帶 notification_id，重試時用它去重", "answered"),
          (2, "送失敗最多要重送幾次？", None, "3 次", "answered"),
          (3, "送失敗之後，要送去哪裡重試？沿用內部 MQ 的 DLQ，還是自建 retry 表？", ["沿用內部 MQ 的 DLQ", "自建 retry 表", "先列出兩者差異"],
           "先自建 retry 表，之後再看要不要換成 DLQ", "answered"),
          (4, "最多重送 3 次，這個上限是「每則通知」還是「每個管道」？例如同一則通知送 Email 失敗 3 次，Slack 還能再試 3 次嗎？",
           ["每則通知共 3 次", "每個管道各 3 次"], None, "open")]
    for seq, q, opts, ans, st in qs:
        cx.execute("INSERT INTO sdd_questions(session_id, seq, question, options, answer, status, answered_at) VALUES (?,?,?,?,?,?,?)",
                   (sid, seq, q, json.dumps(opts, ensure_ascii=False) if opts else None, ans, st, "2026-12-07 10:00:00" if ans else None))
    items = [("goal", "F1-3 重試與冪等：送失敗自動重送，且不會重複寄出。", None),
             ("decision", "失敗後自建 retry 表，先不用 DLQ", 3), ("decision", "最多重送 3 次", 2), ("decision", "以 notification_id 去重", 1),
             ("open", "3 次的上限算每則通知還是每個管道", 4), ("open", "重送間隔固定還是遞增", None),
             ("open", "超過 3 次後要不要通知人", None), ("open", "retry 表保留多久", None),
             ("open", "哪些錯誤算可重試（例如收件者不存在是否重送）", None), ("open", "重送時要不要換管道", None)]
    for kind, text, seq in items:
        cx.execute("INSERT INTO sdd_items(session_id, feature_id, kind, text, from_seq) VALUES (?,?,?,?,?)", (sid, "F1-3", kind, text, seq))
    for tid, title, summ in [("F1-3-1", "重送策略", "間隔與次數規則"), ("F1-3-2", "冪等鍵去重", "以 notification_id 去重"), ("F1-3-3", "失敗告警", "超過上限後通知")]:
        cx.execute("INSERT INTO sdd_proposals(session_id, temp_id, title, summary, parent_ids) VALUES (?,?,?,?,?)",
                   (sid, tid, title, summ, json.dumps(["F1-3"])))
    # plan.md（衍生檔）
    import ops_sdd
    text = ops_sdd.render_plan(ops_sdd.plan_features(cx))
    (root / "specs").mkdir(exist_ok=True)
    (root / "specs" / "plan.md").write_text(text, encoding="utf-8")
    cx.execute("INSERT INTO meta(key, value) VALUES ('plan_hash', ?)", (common.text_hash(text),))
    for sid2, path in cx.execute("SELECT id, path FROM specs").fetchall():
        p = root / path
        if p.exists():
            cx.execute("UPDATE specs SET hash=? WHERE id=?", (common.file_hash(p), sid2))
    # ---- 架構 ----
    for i, name, prov, ver, upd in INFRA:
        cx.execute("INSERT INTO infra_components(id, name, provider, version, updated_on, synced_at) VALUES (?,?,?,?,?,?)",
                   (i, name, prov, ver, upd, "2026-12-05 09:00:00"))
    cx.execute("INSERT INTO infra_updates(component_id, new_version, new_updated_on, change_note, fetched_at) VALUES ('mq','v3.2','2026-12-03','新增延遲訊息','2026-12-05 09:00:00')")
    cx.execute("INSERT INTO infra_updates(component_id, new_version, new_updated_on, change_note, fetched_at) VALUES ('slack-gw','v2.0','2026-12-05','改用新的 token 流程','2026-12-05 09:00:00')")
    cx.execute("INSERT INTO infra_syncs(at, source, summary) VALUES ('2026-12-05 09:00:00','arch/reference/infra-catalog.json','範例資料：2 筆更新待套用')")
    cx.execute("INSERT INTO arch_diagrams(id, feature_id, title, skill, status) VALUES ('arch-f1','F1','F1 通知發送 · 系統架構','diagram-design','active')")
    for i, name, descr, kind, col, y, infra in ARCH_NODES:
        cx.execute("INSERT INTO arch_nodes(diagram_id, id, name, descr, kind, col, y, infra_id) VALUES ('arch-f1',?,?,?,?,?,?,?)",
                   (i, name, descr, kind, col, y, infra))
    for s, e, label, style in ARCH_EDGES:
        cx.execute("INSERT INTO arch_edges(diagram_id, src, dst, label, style) VALUES ('arch-f1',?,?,?,?)", (s, e, label, style))
    for fid, verdict, nodes_, infra_, why in ASSESS:
        cx.execute("INSERT INTO arch_assessments(feature_id, diagram_id, verdict, rationale, node_ids, infra_ids, skill) VALUES (?,'arch-f1',?,?,?,?,'plan-system-design')",
                   (fid, verdict, why, json.dumps(nodes_), json.dumps(infra_)))
    for kind, name, path, note in [("skill", "diagram-design", "arch/skills/diagram-design/SKILL.md", "畫架構圖、流程圖，輸出可編輯的圖"),
                                   ("skill", "tmic-handover-flow-drawing", "arch/skills/tmic-handover-flow-drawing/SKILL.md", "跨邊界交接的流程圖：分區、編號路徑、虛線查詢"),
                                   ("reference", "plan-system-design", "arch/reference/plan-system-design.md", None),
                                   ("reference", "公司 infra 目錄", "arch/reference/infra-catalog.json", "內部提供的元件與限制"),
                                   ("reference", "架構 pattern 清單", "arch/reference/patterns.md", "Outbox、Saga、重試、排程")]:
        cx.execute("INSERT INTO arch_assets(kind, name, path, hash, mounted, note) VALUES (?,?,?,?,1,?)",
                   (kind, name, path, common.file_hash(root / path), note))
    # ---- Dreaming ----
    scope1 = {"read": ["Project「訂單通知服務」的對話", "working folder ~/work/order-notify 的對話"],
              "extract": "決策、領域概念、踩過的坑；不收私人或與專案無關的內容"}
    scope2 = {"read": ["dreaming/notes/ 裡尚未併入的筆記"], "conflict": "新舊內容不一致時，不覆蓋，標成衝突交給你決定"}
    cx.execute("INSERT INTO dream_jobs(id, name, cron, enabled, owner, scope, out_dir) VALUES ('D1','Dreaming 1：抽取筆記','每天 02:00',1,'你',?,?)",
               (json.dumps(scope1, ensure_ascii=False), "~/work/order-notify/dreaming/notes/"))
    cx.execute("INSERT INTO dream_jobs(id, name, cron, enabled, owner, scope, out_dir) VALUES ('D2','Dreaming 2：整理 LLM wiki','每週日 03:00',1,'你',?,?)",
               (json.dumps(scope2, ensure_ascii=False), "~/work/order-notify/dreaming/wiki/"))
    cx.execute("INSERT INTO dream_runs(job_id, started_at, finished_at, status, stats, note) VALUES ('D1','2026-12-07 02:00:00','2026-12-07 02:03:00','success',?,?)",
               (json.dumps({"read": 6, "notes": 4}), "範例資料"))
    cx.execute("INSERT INTO dream_runs(job_id, started_at, finished_at, status, stats, note) VALUES ('D2','2026-12-06 03:00:00','2026-12-06 03:05:00','success',?,?)",
               (json.dumps({"read": 18, "updated": 5, "review": 3}), "範例資料"))
    for fn, title, day, kind, ref, counts, status in NOTES:
        p = f"dreaming/notes/{fn}"
        cx.execute("INSERT INTO notes(path, title, day, source_kind, source_ref, counts, status, hash, run_id) VALUES (?,?,?,?,?,?,?,?,1)",
                   (p, title, day, kind, ref, json.dumps(counts, ensure_ascii=False), status, common.file_hash(root / p)))
    for slug, title in WIKI:
        p = f"wiki/{slug}.md"
        cx.execute("INSERT INTO wiki_pages(path, title, status, version, hash) VALUES (?,?, 'approved', 1, ?)",
                   (p, title, common.file_hash(root / "dreaming" / p)))
    cx.execute("INSERT INTO wiki_reviews(page_path, kind, proposed_path, summary, source_notes, confidence, conflict, run_id) VALUES (?,?,?,?,?,?,0,2)",
               ("wiki/outbox-pattern.md", "new", "dreaming/review/outbox-pattern.md", "訂單與通知在同一個交易寫入，由 relay 發布，避免漏送。", "[1,3,4]", "high"))
    cx.execute("INSERT INTO wiki_reviews(page_path, kind, proposed_path, summary, diff, source_notes, confidence, conflict, run_id) VALUES (?,?,?,?,?,?,?,1,2)",
               ("wiki/retry-policy.md", "update", "dreaming/review/retry-policy.md", "與舊內容有 1 處衝突",
                "- 重試上限 5 次\n+ 重試上限 3 次（11/26 需求訪談決定）", "[5]", "mid"))
    cx.execute("INSERT INTO wiki_reviews(page_path, kind, proposed_path, summary, source_notes, confidence, conflict, run_id) VALUES (?,?,?,?,?,?,0,2)",
               ("wiki/slack-rate-limit.md", "new", "dreaming/review/slack-rate-limit.md", "Slack 每個頻道限流，批次送出要排隊。（只有 1 則來源）", "[4]", "low"))
    for v, path, covers, appr in [(1, "domain/archive/order-notify.v1.md", {"notes": 4, "pages": 3}, "2026-11-28"),
                                  (2, "domain/archive/order-notify.v2.md", {"notes": 9, "pages": 6}, "2026-12-02"),
                                  (3, "domain/order-notify.md", {"notes": 18, "pages": 9}, "2026-12-06")]:
        cx.execute("INSERT INTO domain_knowledge(name, version, path, status, covers, hash, approved_at) VALUES ('order-notify',?,?, 'approved', ?,?,?)",
                   (v, path, json.dumps(covers), common.file_hash(root / path), appr))
    # ---- 幾筆歷史事件（讓「最近變更」不是空的；rev 仍為 0）----
    for ent, at, who, kind, note in [("T-101", "2026-11-26 17:00:00", "你", "task.set", "status: doing → done"),
                                     ("T-102", "2026-12-02 17:00:00", "你", "task.set", "status: doing → done"),
                                     ("T-103", "2026-12-05 11:00:00", "Claude", "task.set", "approval: none → pending"),
                                     ("T-105", "2026-12-06 15:00:00", "你", "task.set", "handoff_to: None → 同事 A"),
                                     ("C-8", "2026-12-05 10:00:00", "Claude + 你", "dag.commit", "v0.3")]:
        cx.execute("INSERT INTO events(entity, at, who, kind, note) VALUES (?,?,?,?,?)", (ent, at, who, kind, note + "（範例資料）"))
    cx.execute("COMMIT")
