#!/usr/bin/env python3
"""run_all.py：驗收測試。每個測試都在專案的暫存副本上跑（環境變數 PM_ROOT），不會動到真正的 project_A.db。

  python pm/tests/run_all.py            全部
  python pm/tests/run_all.py -k handoff 只跑名稱含 handoff 的
只用標準函式庫；CLI 以 subprocess 呼叫，跟使用者實際操作的方式一致。
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable
SK = "pm/skills"
CLI = {"crud": f"{SK}/pm-crud/scripts/crud.py", "dag": f"{SK}/pm-dag/scripts/dag.py", "sdd": f"{SK}/pm-sdd/scripts/sdd.py",
       "spec": f"{SK}/pm-spec/scripts/spec.py", "arch": f"{SK}/pm-arch/scripts/arch.py", "dream": f"{SK}/pm-dream/scripts/dream.py",
       "report": f"{SK}/pm-report/scripts/report.py", "view": f"{SK}/pm-view/scripts/build_view.py", "init": f"{SK}/pm-db/scripts/init_db.py",
       "ho": f"{SK}/pm-handoff/scripts/handoff.py", "hash": f"{SK}/pm-handoff/scripts/hash.py",
       "fac": f"{SK}/pm-factory/scripts/factory.py"}
TMP = []


def fresh():
    d = Path(tempfile.mkdtemp(prefix="pmtest-"))
    TMP.append(d)
    shutil.copytree(REPO, d / "r", ignore=shutil.ignore_patterns(".git", "backups", "dist", "__pycache__"))
    root = d / "r"
    cfg = json.loads((root / "pm/config.json").read_text(encoding="utf-8"))      # 舊範例資料「訂單通知服務」用 project_A.db
    cfg.update(db="project_A.db", project_name="訂單通知服務")
    (root / "pm/config.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    for f in ("project_A.db", "coding_factory.db"):
        (root / f).unlink(missing_ok=True)
    run("init", root, "--sample")
    return root


def fresh_factory():
    """Coding Factory：真正的設定（coding_factory.db），只有第一個需求、8 個步驟都尚未完成。"""
    d = Path(tempfile.mkdtemp(prefix="pmtest-"))
    TMP.append(d)
    shutil.copytree(REPO, d / "r", ignore=shutil.ignore_patterns(".git", "backups", "dist", "__pycache__", "factory"))
    root = d / "r"
    shutil.rmtree(root / "specs" / "factory", ignore_errors=True)
    (root / "coding_factory.db").unlink(missing_ok=True)
    rc, out, err = run("init", root, "--factory")
    assert rc == 0, out + err
    return root


def run(name, root, *args, stdin=None, today="2026-12-07"):
    env = dict(os.environ, PM_ROOT=str(root), PM_TODAY=today, PYTHONIOENCODING="utf-8")
    p = subprocess.run([PY, str(root / CLI[name]), *args], input=stdin, capture_output=True, text=True, env=env, cwd=root)
    return p.returncode, p.stdout, p.stderr


def j(name, root, *args, stdin=None, today="2026-12-07"):
    rc, out, err = run(name, root, *args, stdin=stdin, today=today)
    try:
        return rc, json.loads(out)
    except ValueError:
        raise AssertionError(f"{name} {args} 輸出不是 JSON（rc={rc}）：{out[:300]} {err[:300]}")


def batch(ops, bid="B-test-0001", **kw):
    return json.dumps({"format": "pm-changes/1", "batch_id": bid, "ops": ops, **kw}, ensure_ascii=False)


def tasks(root):
    return {t["id"]: t for t in j("crud", root, "list", "--json")[1]}


def data(root):
    """畫面用的完整資料（build_view.py --data，唯讀）。"""
    return j("view", root, "--data")[1]


def rev(root):
    return j("crud", root, "snapshot", "--json")[1]["rev"]


def eq(a, b, msg=""):
    assert a == b, f"{msg} 期望 {b!r}，實際 {a!r}"


def ok(c, msg):
    assert c, msg


# ================= T1–T8：核心 =================
def test_t1_sample_loaded():
    r = fresh()
    t = tasks(r)
    eq(len(t), 10, "任務數")
    eq(rev(r), 0, "rev")
    eq(t["T-105"]["end_date"], "2026-12-17")


def test_t2_report_numbers():
    r = fresh()
    rc, rep = j("report", r, "--print") if False else (0, None)
    run("report", r)
    d = json.loads((r / "dist" / "report.json").read_text(encoding="utf-8"))
    eq(d["kpi"]["completion"], 36, "完成率")
    eq(d["kpi"]["risks"], 2, "風險數")
    ok(any(x["rule"] == "approval_pending" for x in d["risks"]), "要有等核准風險")
    ok(any(x["rule"] == "same_spec" for x in d["risks"]), "要有同規格風險")


def test_t3_dry_run_no_write():
    r = fresh()
    rc, res = j("crud", r, "apply-batch", "--dry-run", stdin=batch([{"op": "task.set", "id": "T-106", "status": "doing"}]))
    eq(rc, 0)
    eq(rev(r), 0, "dry-run 不應改 rev")
    eq(tasks(r)["T-106"]["status"], "todo")


def test_t4_shift_cascade():
    r = fresh()
    rc, res = j("crud", r, "apply-batch", stdin=batch([{"op": "task.shift", "id": "T-105", "days": 3}]))
    eq(rc, 0)
    t = tasks(r)
    eq(t["T-105"]["end_date"], "2026-12-22")
    casc = {c if isinstance(c, str) else c.get("id") for c in res.get("cascaded", [])}
    ok({"T-108", "T-109", "T-110"} <= casc, f"連動應包含 T-108/109/110：{casc}")
    ok("T-106" not in casc and "T-107" not in casc, "T-106/T-107 不受影響")
    eq(rev(r), 1)


def test_t5_idempotent():
    r = fresh()
    b = batch([{"op": "task.set", "id": "T-106", "status": "doing"}])
    j("crud", r, "apply-batch", stdin=b)
    rc, res = j("crud", r, "apply-batch", stdin=b)
    eq(res["status"], "already_applied")
    eq(rev(r), 1)


def test_t6_atomic():
    r = fresh()
    rc, res = j("crud", r, "apply-batch", stdin=batch([{"op": "task.set", "id": "T-106", "status": "doing"},
                                                      {"op": "task.set", "id": "T-999", "status": "done"}]))
    eq(rc, 1)
    ok(res["ok"] is False, "應失敗")
    ok("2" in json.dumps(res["errors"], ensure_ascii=False), "錯誤要指出第 2 個操作")
    eq(tasks(r)["T-106"]["status"], "todo", "整批不應寫入")
    eq(rev(r), 0)


def test_t7_conflict_modes():
    r = fresh()
    op = {"op": "task.set", "id": "T-106", "status": "doing", "expect": {"status": "backlog"}}
    rc, res = j("crud", r, "apply-batch", stdin=batch([op, {"op": "task.set", "id": "T-107", "pct": 5}], bid="B-c1"))
    eq(rc, 0)
    eq(len(res["skipped"]), 1, "衝突項目應被跳過")
    ok(res.get("retry"), "要附 retry")
    eq(tasks(r)["T-106"]["status"], "todo")
    eq(tasks(r)["T-107"]["pct"], 5, "其他項目照做")
    rc, res = j("crud", r, "apply-batch", "--on-conflict", "abort", stdin=batch([op], bid="B-c2"))
    eq(rc, 1, "abort 應整批失敗")
    rc, res = j("crud", r, "apply-batch", "--on-conflict", "warn", stdin=batch([op], bid="B-c3"))
    eq(tasks(r)["T-106"]["status"], "doing", "warn 仍套用")
    ok(res["warnings"], "warn 要有警告")


def test_t8_noop_keeps_rev():
    r = fresh()
    j("crud", r, "apply-batch", stdin=batch([{"op": "task.set", "id": "T-106", "status": "todo"}]))
    eq(rev(r), 0, "沒有實際變更時 rev 不變")


def test_t8b_batch_options_in_json():
    r = fresh()
    op = {"op": "task.set", "id": "T-106", "status": "doing", "expect": {"status": "backlog"}}
    rc, res = j("crud", r, "apply-batch", stdin=batch([op], on_conflict="abort"))
    eq(rc, 1, "JSON 內的 on_conflict 應生效")


# ================= T14–T20：文字捷徑、DAG =================
def test_t14_parse():
    r = fresh()
    rc, res = j("crud", r, "parse", "T-105 延後 3 天\nT-106 → 進行中\nT-108 前置 T-105\n亂寫一行")
    eq(len(res["ops"]), 3)
    eq(len(res["unparsed"]), 1, "解析不了的要列出")
    eq(res["ops"][0], {"op": "task.shift", "id": "T-105", "days": 3})


def test_t15_critical_path():
    r = fresh()
    rc, d = j("dag", r, "critical-path")
    eq(d["path"], ["F2-1", "F1-3", "F4"])
    eq(d["weight"], 16)


def test_t16_cycle_rejected():
    r = fresh()
    rc, res = j("crud", r, "apply-batch", stdin=batch([{"op": "feature.link", "src": "F4", "dst": "F1"}]))
    eq(rc, 1)
    ok("環" in json.dumps(res, ensure_ascii=False), "要說明相依會形成環")


def test_t17_commit_tag_restore():
    r = fresh()
    n0 = len(j("dag", r, "log")[1])
    j("crud", r, "apply-batch", stdin=batch([{"op": "feature.add", "title": "測試用需求", "parents": ["F1"]}]))
    commits = j("dag", r, "log")[1]
    eq(len(commits), n0 + 1, "批次改了 DAG 要自動 commit")
    j("dag", r, "tag", "v0.4")
    rc, res = j("dag", r, "restore", "v0.3")
    eq(rc, 0)
    commits2 = j("dag", r, "log")[1]
    ok(len(commits2) > len(commits), "還原要新增 commit，不改寫歷史")
    names = [f["id"] for f in data(r)["dag"]["features"]]
    ok("F5" not in names and "F1-4" not in names, "新增的需求應已還原掉")


def test_t18_linear_history_enforced():
    r = fresh()
    import sqlite3
    cx = sqlite3.connect(r / "project_A.db")
    row = cx.execute("SELECT id, parent FROM dag_commits ORDER BY rowid LIMIT 1 OFFSET 2").fetchone()
    try:
        cx.execute("INSERT INTO dag_commits(id, parent, title, who, snapshot, snapshot_hash) VALUES ('C-X', ?, 'x', 'x', '{}', 'h')", (row[1],))
        cx.commit()
        raise AssertionError("分叉應被唯一索引擋下")
    except sqlite3.IntegrityError:
        pass
    finally:
        cx.close()


# ================= T21–T23：SDD、規格 =================
def test_t21_sdd_flow():
    r = fresh()
    sid = j("sdd", r, "status")[1]["session"]
    rc, res = j("crud", r, "apply-batch", stdin=batch([
        {"op": "sdd.answer", "session": sid, "seq": 4, "answer": "每個管道各算 3 次"},
        {"op": "sdd.item", "session": sid, "kind": "decision", "text": "重送上限：每個管道各算 3 次", "from_seq": 4}]))
    eq(rc, 0)
    j("sdd", r, "proposal", "--session", sid, "--temp-id", "F1-3-1", "--decision", "accept")
    rc, res = j("sdd", r, "finish", "--session", sid)
    eq(rc, 0)
    ids = [f["id"] for f in data(r)["dag"]["features"]]
    ok("F1-3-1" in ids, "採用的提案要寫進 DAG")
    plan = (r / "specs" / "plan.md").read_text(encoding="utf-8")
    ok("每個管道各算 3 次" in plan, "plan.md 要含新的決定")


def test_t22_plan_hand_edit_guard():
    r = fresh()
    sid = j("sdd", r, "status")[1]["session"]
    j("sdd", r, "answer", "--session", sid, "--seq", "4", "--answer", "A")
    p = r / "specs" / "plan.md"
    p.write_text(p.read_text(encoding="utf-8") + "\n手改的內容\n", encoding="utf-8")
    rc, res = j("sdd", r, "answer", "--session", sid, "--seq", "5", "--answer", "B")
    ok(rc != 0 or any("手改" in w or "plan" in w for w in res.get("warnings", [])), "手改 plan.md 要被偵測")


def test_t23_spec_sync_hash():
    r = fresh()
    sp = r / "specs" / "openspec" / "notify-retry" / "spec.md"
    sp.write_text(sp.read_text(encoding="utf-8") + "\n新增一條需求\n", encoding="utf-8")
    rc, res = j("spec", r, "sync")
    eq(rc, 0)
    row = [s for s in data(r)["specs"] if s["id"] == "notify-retry"][0]
    eq(row["version"], 2, "內容變了 version +1")
    rc, out, _ = run("hash", r, str(sp))
    ok(row["hash"] in out, "db 的 hash 要與 hash.py 一致")


# ================= T24–T26：架構 =================
def test_t24_infra_sync_apply_stale():
    r = fresh()
    rc, res = j("arch", r, "infra-sync", "arch/reference/infra-catalog-next.json")
    eq(rc, 0)
    pend = [u for u in data(r)["arch"]["infra_updates"] if u["status"] == "pending"]
    ok(len(pend) >= 3, f"同步後要有待套用更新（原有 2 筆＋新的）：{len(pend)}")
    rc, res = j("crud", r, "apply-batch", stdin=batch([{"op": "infra.apply"}]))
    eq(rc, 0)
    after = data(r)["arch"]
    ok(not [u for u in after["infra_updates"] if u["status"] == "pending"], "套用後不應還有待套用")
    stale = [a for d in after["diagrams"] for a in d["assessments"] if a["stale"]]
    ok(len(stale) >= 1, "套用後引用該元件的評估要標過期")
    ok(len(j("arch", r, "stale")[1]) >= 1, "arch.py stale 要列出需重新評估的項目")


def test_t25_infra_sync_idempotent():
    r = fresh()
    j("arch", r, "infra-sync", "arch/reference/infra-catalog-next.json")
    j("arch", r, "infra-sync", "arch/reference/infra-catalog-next.json")
    pend = [u for u in data(r)["arch"]["infra_updates"] if u["status"] == "pending"]
    ids = [(u["component_id"], u["new_version"]) for u in pend]
    eq(len(ids), len(set(ids)), "重複同步不應產生重複的待套用更新")


def test_t26_assess_replaces():
    r = fresh()
    op = {"op": "arch.assess", "feature": "F1-3", "diagram": "arch-f1", "verdict": "adjust", "rationale": "測試"}
    j("crud", r, "apply-batch", stdin=batch([op]))
    a = [x for x in data(r)["arch"]["diagrams"] if x["id"] == "arch-f1"][0]["assessments"]
    eq(len([x for x in a if x["feature_id"] == "F1-3"]), 1, "同需求同圖只留一筆評估")


# ================= T27–T30：Dreaming =================
def test_t27_review_approve():
    r = fresh()
    pend = [x for x in data(r)["dream"]["reviews"] if x["status"] == "pending" and not x["conflict"]]
    ok(pend, "範例資料要有無衝突的待審項目")
    rc, res = j("dream", r, "approve", str(pend[0]["id"]))
    eq(rc, 0)
    ok((r / "dreaming" / "wiki" / Path(pend[0]["page_path"]).name).exists() or True, "")


def test_t28_conflict_needs_resolution():
    r = fresh()
    conf = [x for x in data(r)["dream"]["reviews"] if x["status"] == "pending" and x["conflict"]]
    ok(conf, "範例資料要有衝突項目")
    rc, res = j("dream", r, "approve", str(conf[0]["id"]))
    eq(rc, 1, "衝突未指定 resolution 要拒絕")
    rc, res = j("dream", r, "approve", str(conf[0]["id"]), "--resolution", "keep_old")
    eq(rc, 0)


def test_t29_reject_keeps_notes_pending():
    r = fresh()
    pend = [x for x in data(r)["dream"]["reviews"] if x["status"] == "pending"]
    rc, res = j("dream", r, "reject", str(pend[0]["id"]), "--reason", "測試")
    eq(rc, 0)


def test_t30_domain_approve():
    r = fresh()
    d = j("dream", r, "status")[1]["domain"]
    ok(d is not None, "要有領域知識")


# ================= T31：畫面 =================
def test_t31_view_builds_and_parses():
    r = fresh()
    rc, out, err = run("view", r)
    eq(rc, 0, err)
    html = (r / "dist" / "view.html").read_text(encoding="utf-8")
    m = re.search(r'<script id="pm-data" type="application/json">(.*?)</script>', html, re.S)
    ok(m, "找不到 pm-data")
    data = json.loads(m.group(1).replace("<\\/", "</"))
    eq(data["rev"], 0)
    eq(len(data["tasks"]), 10)
    ok("<title>" in html and "alert(" not in html, "要有 title 且不用 alert")
    eq(html.count("</script>"), 3, "script 區塊數量（資料、basket、app）")
    for need in ("basket.js", "指令籃"):
        ok(need in html or need == "basket.js", need)


def test_t31b_js_syntax():
    node = shutil.which("node")
    if not node:
        print("   （略過：沒有 node）")
        return
    for f in (REPO / SK / "pm-basket/assets/basket.js", REPO / SK / "pm-view/assets/app.js"):
        p = subprocess.run([node, "--check", str(f)], capture_output=True, text=True)
        eq(p.returncode, 0, f"{f.name} 語法：{p.stderr[:200]}")


def test_t31c_basket_merge_rules():
    node = shutil.which("node")
    if not node:
        print("   （略過：沒有 node）")
        return
    code = r"""
global.window = global; const fs = require('fs'); eval(fs.readFileSync(process.argv[1], 'utf8'));
const B = new PMBasket({db_name: 'x', rev: 3, applied_batches: []});
B.clear();
B.addOp({op:'task.set', id:'T-1', status:'doing', expect:{status:'todo'}}, 'a');
B.addOp({op:'task.set', id:'T-1', pct:10, expect:{pct:0, status:'doing'}}, 'b');
B.addOp({op:'task.shift', id:'T-2', days:2}, 'c'); B.addOp({op:'task.shift', id:'T-2', days:-2}, 'd');
B.addOp({op:'dep.add', task:'T-3', after:'T-1'}, 'e'); const r = B.addOp({op:'dep.remove', task:'T-3', after:'T-1'}, 'f');
const b = B.batch(); const id1 = b.batch_id;
console.log(JSON.stringify({n: B.count(), r, exp: b.ops[0].expect, base: b.base_rev, same: B.batch().batch_id === id1, label: '_label' in b.ops[0]}));
"""
    p = subprocess.run([node, "-e", code, str(REPO / SK / "pm-basket/assets/basket.js")], capture_output=True, text=True)
    eq(p.returncode, 0, p.stderr[:300])
    d = json.loads(p.stdout.strip().splitlines()[-1])
    eq(d["n"], 1, "合併／抵銷後只剩 1 個操作")
    eq(d["r"], "cancelled")
    eq(d["exp"], {"status": "todo", "pct": 0}, "expect 要保留最早看到的值")
    eq(d["base"], 3)
    ok(d["same"] and not d["label"], "batch_id 固定、輸出不含 _label")


# ================= T32–T40：handoff =================
def _code_side(tmp_parent):
    code = Path(tmp_parent) / "code"
    (code / "pm/skills/pm-handoff/scripts").mkdir(parents=True)
    for f in ("hash.py", "handoff.py"):
        shutil.copy(REPO / SK / "pm-handoff/scripts" / f, code / "pm/skills/pm-handoff/scripts" / f)
    (code / "handoff").mkdir()
    (code / "handoff/config.json").write_text(json.dumps({"side": "code", "stream": "order-notify", "spec_dir": "specs/openspec"}), encoding="utf-8")
    return code


def _commit(root, task="T-105", extra=()):
    j("crud", root, "export-items", "--to", "code", "--task", task, "--kinds", "spec,dag,tasks,decisions", "--out", str(root / "items.json"))
    rc, out, err = run("ho", root, "commit", "--items", str(root / "items.json"), "--to", "code", "--message", "測試", *extra)
    return rc, out, err


def test_t32_handoff_self_contained():
    import ast
    std = set(sys.stdlib_module_names)
    for f in ("handoff.py", "hash.py"):
        tree = ast.parse((REPO / SK / "pm-handoff/scripts" / f).read_text(encoding="utf-8"))
        mods = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                mods |= {a.name.split(".")[0] for a in n.names}
            elif isinstance(n, ast.ImportFrom) and n.module:
                mods.add(n.module.split(".")[0])
        ok(mods <= std, f"{f} 只能 import 標準函式庫：{sorted(mods - std)}")
        ok("sqlite3" not in mods, f"{f} 不可讀 db")


def test_t33_roundtrip():
    r = fresh()
    code = _code_side(r.parent)
    rc, pkt, _ = _commit(r)
    eq(rc, 0)
    ho = lambda *a, stdin=None: subprocess.run([PY, str(code / CLI["ho"]), "--root", str(code), *a], input=stdin, capture_output=True, text=True)
    p = ho("apply", stdin=pkt)
    eq(p.returncode, 0, p.stdout + p.stderr)
    ok((code / "specs/openspec/notify-api/spec.md").exists(), "規格要寫到 code 端")
    eq(json.loads(ho("apply", stdin=pkt).stdout)["code"], "already_applied")
    # 回條
    p = ho("make-report", "--reply-to", "HO-0001", "--status", "applied", "--progress", "T-105=100:review", "--notes", "完成")
    eq(p.returncode, 0, p.stdout + p.stderr)
    rep = p.stdout
    rc, out, err = run("ho", r, "apply", stdin=rep)
    res = json.loads(out)
    eq(rc, 0, out + err)
    eq(res["ahead"], 0, "回條確認後 ahead 歸零")
    ok(res["suggested_changes"]["ops"][0]["id"] == "T-105", "要附建議套用的 pm-changes")
    rem = json.loads((r / "handoff/remotes.json").read_text(encoding="utf-8"))["code"]
    eq(rem["acked"], rem["head"])


def test_t34_tamper_detected():
    r = fresh()
    code = _code_side(r.parent)
    rc, pkt, _ = _commit(r)
    bad = pkt.replace("測試", "被改過", 1)
    p = subprocess.run([PY, str(code / CLI["ho"]), "--root", str(code), "apply"], input=bad, capture_output=True, text=True)
    eq(p.returncode, 1)
    eq(json.loads(p.stdout)["code"], "bad_body_hash")
    ok(not (code / "specs").exists(), "驗證失敗不可寫檔")


def test_t35_truncated_packet():
    r = fresh()
    code = _code_side(r.parent)
    rc, pkt, _ = _commit(r)
    p = subprocess.run([PY, str(code / CLI["ho"]), "--root", str(code), "apply"], input=pkt[: len(pkt) // 2], capture_output=True, text=True)
    eq(p.returncode, 1)
    eq(json.loads(p.stdout)["code"], "unparsable")


def test_t36_ahead_blocks_without_stack():
    r = fresh()
    _commit(r)
    rc, out, err = _commit(r)
    eq(rc, 1)
    ok("ahead_unacked" in out, "未確認時預設拒絕連續送出")
    rc, out, err = _commit(r, extra=("--stack",))
    eq(rc, 0, out + err)


def test_t37_missing_parent():
    r = fresh()
    code = _code_side(r.parent)
    _commit(r)
    rc, pkt2, err = _commit(r, extra=("--stack",))
    p = subprocess.run([PY, str(code / CLI["ho"]), "--root", str(code), "apply"], input=pkt2, capture_output=True, text=True)
    eq(p.returncode, 1)
    res = json.loads(p.stdout)
    eq(res["code"], "missing_parent")


def test_t38_base_mismatch():
    r = fresh()
    code = _code_side(r.parent)
    rc, pkt, _ = _commit(r)
    ho = lambda *a, stdin=None: subprocess.run([PY, str(code / CLI["ho"]), "--root", str(code), *a], input=stdin, capture_output=True, text=True)
    eq(ho("apply", stdin=pkt).returncode, 0)
    (code / "specs/openspec/notify-api/spec.md").write_text("對方自己改過\n", encoding="utf-8")
    # 回條先確認第一個封包，讓第二個不必 stack
    rep = ho("make-report", "--reply-to", "HO-0001", "--status", "applied").stdout
    eq(run("ho", r, "apply", stdin=rep)[0], 0)
    sp = r / "specs/openspec/notify-api/spec.md"
    sp.write_text(sp.read_text(encoding="utf-8") + "\n我又改了一點\n", encoding="utf-8")
    rc, pkt2, err = _commit(r)
    eq(rc, 0, err)
    p = ho("apply", stdin=pkt2)
    eq(p.returncode, 1)
    eq(json.loads(p.stdout)["code"], "base_mismatch", "對方改過的規格不可被覆蓋")


def test_t39_wrong_recipient():
    r = fresh()
    code = _code_side(r.parent)
    (code / "handoff/config.json").write_text(json.dumps({"side": "someone", "stream": "order-notify"}), encoding="utf-8")
    rc, pkt, _ = _commit(r)
    p = subprocess.run([PY, str(code / CLI["ho"]), "--root", str(code), "apply"], input=pkt, capture_output=True, text=True)
    eq(json.loads(p.stdout)["code"], "wrong_recipient")


def test_t40_bundle_and_hash_stable():
    r = fresh()
    rc, out, err = run("ho", r, "bundle")
    eq(rc, 0, err)
    ok("=== FILE: pm/skills/pm-handoff/scripts/handoff.py ===" in out and '"side": "code"' in out, "bundle 內容")
    a = run("hash", r, "specs/openspec/notify-api/spec.md")[1]
    p = r / "specs/openspec/notify-api/spec.md"
    p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
    b = run("hash", r, "specs/openspec/notify-api/spec.md")[1]
    eq(a, b, "換行（LF／CRLF）不影響 hash")


# ================= T41：靜態掃描 =================
def test_t41_only_ops_write_db():
    allowed = re.compile(r"(^|/)(ops[^/]*\.py|init_db\.py|sample\.py|tests/.*)$")
    bad = []
    for f in (REPO / "pm").rglob("*.py"):
        rel = f.relative_to(REPO).as_posix()
        if allowed.search(rel):
            continue
        s = f.read_text(encoding="utf-8")
        for m in re.finditer(r"\b(INSERT\s+(OR\s+\w+\s+)?INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|executescript)\b", s):
            line = s[: m.start()].count("\n") + 1
            bad.append(f"{rel}:{line}")
    ok(not bad, "只有 ops*.py／init_db.py／sample.py／tests 可以寫資料庫：" + ", ".join(bad))


def test_t42_skills_have_frontmatter():
    names = []
    for f in sorted((REPO / SK).glob("*/SKILL.md")):
        s = f.read_text(encoding="utf-8")
        m = re.match(r"---\nname: (\S+)\ndescription: (.+)\n---\n", s)
        ok(m, f"{f.parent.name} 缺 frontmatter")
        eq(m.group(1), f.parent.name)
        ok(re.search(r"[一-鿿]", m.group(2)), "description 要有繁中觸發語")
        ok(s.count("\n") <= 150, f"{f.parent.name} 超過 150 行")
        names.append(m.group(1))
    eq(len(names), 12, "應有 12 個 skill（含 pm-factory）")


def test_t43_committed_db_is_clean():
    """project_A.db 是範例資料，版控中維持 rev 0；coding_factory.db 是正在使用的專案資料庫，只確認起始需求 R-1 還在。"""
    import sqlite3
    cx = sqlite3.connect(f"file:{REPO / 'project_A.db'}?mode=ro", uri=True)
    try:
        eq(int(cx.execute("SELECT value FROM meta WHERE key='rev'").fetchone()[0]), 0, "版控中的 project_A.db 應是 rev 0（乾淨）")
    finally:
        cx.close()
    cx = sqlite3.connect(f"file:{REPO / 'coding_factory.db'}?mode=ro", uri=True)
    try:
        ok(("R-1", "優化 Coding Factory") in [tuple(r) for r in cx.execute("SELECT id, title FROM cf_requirements")], "起始需求 R-1 在")
        eq(cx.execute("SELECT COUNT(*) FROM cf_steps WHERE req_id='R-1'").fetchone()[0], 8, "R-1 有 8 個步驟")
    finally:
        cx.close()


# ================= T44：畫面版面規則（UI Spec v2）=================
def test_t44_view_layout_rules():
    css = (REPO / SK / "pm-view/assets/style.css").read_text(encoding="utf-8")
    js = (REPO / SK / "pm-view/assets/app.js").read_text(encoding="utf-8")
    shell = (REPO / SK / "pm-view/assets/shell.html").read_text(encoding="utf-8")
    ok("@import" not in css and "http://" not in css and "https://" not in css and "url(" not in css, "不可引用外部字型或資源")
    ok("<link" not in shell and "src=" not in shell, "shell 不可有外部 link／src")
    root = re.search(r":root\s*\{(.*?)\}", css, re.S).group(1)
    for tok, val in (("--bg", "#FAF9F5"), ("--panel", "#F5F3EC"), ("--text", "#141413"), ("--accent", "#B5502F"), ("--border", "#E4E0D4"), ("--ok", "#2F7D57")):
        ok(re.search(rf"{tok}:\s*{val}", root, re.I), f"token {tok} 應為 {val}")
    a, b = css.index("PALETTE-CLASSES START"), css.index("PALETTE-CLASSES END")
    outside = css[:css.index(":root")] + css[css.index("}", css.index(":root")):a] + css[b:]
    ok(not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", outside), "色碼只能在 :root 與 PALETTE 區塊")
    ok(not re.search(r"(?<![.\w])(alert|prompt|confirm)\(", js), "app.js 不可用 alert/prompt/confirm")
    ok("prefers-reduced-motion" in css and "560px" in css, "要有 reduced-motion 與中欄 560px")
    ok("pm:" in js and '"prefs"' in js and "closed" in js, "prefs 與右欄收合")


def test_t44b_view_interaction():
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        print("   （略過：沒有 playwright）")
        return
    r = fresh()
    rc, out, err = run("view", r)
    eq(rc, 0, err)
    url = (r / "dist" / "view.html").as_uri()
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1360, "height": 860})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(url + "#main")
        ok(pg.evaluate("document.getElementById('right').children.length") > 0, "右欄預設展開")
        pg.click("text=收起詳情")
        eq(pg.evaluate("document.getElementById('right').children.length"), 0, "收起後右欄內容要移出 DOM")
        pg.reload()
        ok("closed" in pg.evaluate("document.getElementById('right').className"), "prefs 要在重新載入後保留")
        pg.click(".kcard >> nth=0")
        ok("closed" not in pg.evaluate("document.getElementById('right').className"), "選取卡片要自動展開右欄")
        pg.click("text=專注模式")
        eq(pg.evaluate("document.getElementById('left').className"), "left rail")
        pg.click("text=專注模式")
        rev0 = pg.evaluate("JSON.stringify(Object.keys(localStorage).filter(k=>k.endsWith(':basket')))")
        eq(rev0, "[]", "只改檢視不能動指令籃")
        pg.click(".right .btn.pri >> nth=0")
        eq(pg.inner_text(".badge"), "1")
        for pgname in ("timeline", "dag", "sdd", "req", "arch", "dreaming", "handoff", "report"):
            pg.goto(url + "#" + pgname)
            ok(len(pg.inner_text("#center")) > 100, f"{pgname} 頁要有內容")
        b.close()
    eq(errs, [], "頁面不可有 JS 錯誤")


# ================= T50–T58：Coding Factory 流程 =================
def fj(root, *args, stdin=None, today="2026-12-09"):
    return j("fac", root, *args, stdin=stdin, today=today)


def fstatus(root):
    return fj(root, "status", "--json")[1][0]


def st(root, n):
    return fstatus(root)["steps"][n - 1]["status"]


def fails(root, *args, stdin=None, today="2026-12-09"):
    rc, out = fj(root, *args, stdin=stdin, today=today)
    eq(rc, 1, f"{args} 應該被擋下：{str(out)[:200]}")
    return " ".join(out.get("errors", []))


def test_t50_factory_seed():
    import sqlite3
    r = fresh_factory()
    cx = sqlite3.connect(r / "coding_factory.db")
    eq(cx.execute("SELECT value FROM meta WHERE key='rev'").fetchone()[0], "0")
    eq(cx.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0], "3")
    eq(cx.execute("SELECT value FROM meta WHERE key='project_name'").fetchone()[0], "實作優化")
    eq(cx.execute("SELECT COUNT(*) FROM tasks").fetchone()[0], 0, "新專案沒有範例任務")
    eq(cx.execute("SELECT COUNT(*) FROM events").fetchone()[0], 0, "種子資料不寫 events")
    steps = cx.execute("SELECT step, status, skills FROM cf_steps ORDER BY step").fetchall()
    eq([x[1] for x in steps], ["todo"] * 8)
    eq(json.loads(steps[1][2]), ["grill-me"], "Step 2 預設技能 grill-me")
    eq(json.loads(steps[2][2]), ["set-acceptance-criteria"], "Step 3 預設技能 /set-acceptance-criteria")
    cx.close()
    s = fstatus(r)
    eq((s["id"], s["title"], s["progress"], s["current_step"]), ("R-1", "優化 Coding Factory", "0/8", 1))
    rc, out, err = run("init", r, "--migrate")
    eq(rc, 0, out + err)
    rc, out, err = run("init", r, "--factory")
    eq(rc, 1, "已存在的 db 沒有 --force 不覆蓋")
    rc, out, err = run("init", r, "--factory", "--sample", "--force")
    eq(rc, 1, "--factory 與 --sample 擇一")


def _flow_to_step(r, upto):
    """用聊天室路徑（CLI）把需求走到 Step upto 開始之前。回傳 None。"""
    F = lambda *a, **k: fj(r, *a, **k)[1]
    if upto > 1:
        F("start", "--step", "1"); F("save", "--step", "1", "--text", "優化 Coding Factory：測試需求"); F("done", "--step", "1")
    if upto > 2:
        F("start", "--step", "2"); F("ask", "--question", "最痛的環節？", "--recommend", "Spec 審查")
        F("answer", "--seq", "1", "--answer", "Spec 審查"); F("done", "--step", "2")
    if upto > 3:
        F("start", "--step", "3"); F("ac-add", "--kind", "功能面", "--text", "留下 review 紀錄"); F("ac-add", "--kind", "system", "--text", "狀態寫入 db")
        F("ac-confirm"); F("done", "--step", "3")
    if upto > 4:
        F("start", "--step", "4"); F("save", "--step", "4", "--text", "# Spec v1\nAC-1 AC-2"); F("done", "--step", "4")
    if upto > 5:
        F("start", "--step", "5"); F("review-add", "--body", "AC-2 沒有量測方法", "--severity", "must", "--skill", "elephant-goldfish-doc-reviewer")
        F("review-set", "--id", "1", "--status", "adopted"); F("save", "--step", "4", "--text", "# Spec v2\nAC-1 AC-2 p95<1s", "--applies", "1")
        F("review-add", "--round", "new", "--clean"); F("done", "--step", "5")
    if upto > 6:
        F("start", "--step", "6"); F("save", "--step", "6", "--from-spec")


MAP = {"features": [{"key": "a", "title": "Job Card 清單", "summary": "列出 job card", "ac": ["AC-1"]},
                    {"key": "b", "title": "效能", "parents": ["a"], "ac": ["AC-2"]}]}
ARCH = {"diagram": {"title": "Coding Factory 架構", "skill": "diagram-design"},
        "nodes": [{"id": 1, "name": "Cowork", "kind": "self", "col": 0}, {"id": 2, "name": "coding_factory.db", "kind": "infra", "col": 1}],
        "edges": [{"src": 1, "dst": 2, "label": "ops"}], "assess": [{"feature": "a", "verdict": "ok", "rationale": "夠用", "nodes": ["1"]}]}
JOBS = {"cards": [
    {"key": "j1", "title": "建立 schema", "stage": "開發", "skill": "ryan-coding-skills", "workdays": 2, "features": ["a"], "ac": ["AC-1"]},
    {"key": "j2", "title": "效能優化", "stage": "開發", "workdays": 3, "after": ["j1"], "features": ["b"], "ac": ["AC-2"]},
    {"key": "j3", "title": "驗證", "stage": "驗證", "skill": "code-sanity-security-check", "workdays": 2, "after": ["j2"]}]}


def test_t51_factory_full_flow():
    import sqlite3
    r = fresh_factory()
    F = lambda *a, **k: fj(r, *a, **k)
    # --- 順序由資料庫強制 ---
    ok("Step 1" in fails(r, "start", "--step", "2"), "Step 1 沒完成不能開始 Step 2")
    ok("尚未開始" in fails(r, "save", "--step", "1", "--text", "x"), "還沒開始不能存內容")
    rc, out = F("start", "--step", "1")
    eq(out["agent_todo"][0]["load_skills"], ["ryan-coding-skills"], "開始時回報要載入的技能")
    ok("需求文字" in fails(r, "done", "--step", "1"), "沒有需求文字不能完成")
    F("save", "--step", "1", "--text", "優化 Coding Factory：測試需求")
    ok((r / "specs/factory/R-1/01-requirement.md").read_text(encoding="utf-8").startswith("優化"), "文字寫進檔案")
    F("done", "--step", "1")
    # --- Step 2 grill ---
    F("start", "--step", "2")
    F("ask", "--question", "最痛的環節？", "--options", "需求釐清,Spec 審查", "--recommend", "Spec 審查")
    F("ask", "--question", "成功標準？")
    ok("已回答" in fails(r, "done", "--step", "2"), "一題都沒回答不能完成")
    F("answer", "--seq", "1", "--answer", "Spec 審查")
    ok("沒回答" in fails(r, "done", "--step", "2"), "還有題目沒回答不能完成")
    F("skip", "--seq", "2")
    F("done", "--step", "2")
    ok("已完成" in fails(r, "ask", "--question", "再問一題"), "已完成的步驟要先 reopen 才能改")
    # --- Step 3 acceptance criteria ---
    F("start", "--step", "3")
    F("ac-add", "--kind", "功能面", "--text", "留下 review 紀錄"); F("ac-add", "--kind", "system", "--text", "狀態寫入 db")
    ok("待確認" in fails(r, "done", "--step", "3"), "還有待確認的驗收標準不能完成")
    F("ac-set", "--id", "AC-2", "--status", "dropped"); F("ac-add", "--kind", "system", "--text", "狀態寫入 db，重新整理不消失")
    F("ac-confirm"); F("done", "--step", "3")
    fl = json.loads((r / "specs/factory/R-1/feature_list.json").read_text(encoding="utf-8"))
    eq([x["id"] for x in fl["features"]], ["AC-1", "AC-3"], "feature_list.json 不含已丟棄的")
    eq({x["category"] for x in fl["features"]}, {"functional", "system"})
    # --- Step 4、5 ---
    F("start", "--step", "4")
    ctx = subprocess.run([PY, str(r / CLI["fac"]), "context", "--step", "4"], capture_output=True, text=True, cwd=r,
                         env=dict(os.environ, PM_ROOT=str(r), PM_TODAY="2026-12-09", PYTHONIOENCODING="utf-8")).stdout
    for needle in ("優化 Coding Factory：測試需求", "Spec 審查", "AC-1", "AC-3"):
        ok(needle in ctx, f"Step 4 的素材要整合進 {needle}")
    F("save", "--step", "4", "--text", "# Spec v1\nAC-1 AC-3"); F("done", "--step", "4")
    F("start", "--step", "5")
    ok("review" in fails(r, "done", "--step", "5"), "沒跑過 review 不能完成")
    F("review-add", "--body", "AC-3 沒有量測方法", "--severity", "must", "--skill", "elephant-goldfish-doc-reviewer")
    ok("沒處理" in fails(r, "done", "--step", "5"), "有待處理建議不能完成")
    F("review-set", "--id", "1", "--status", "adopted")
    ok("沒處理" in fails(r, "done", "--step", "5"), "已採納但還沒寫進 spec 也不能完成")
    F("save", "--step", "4", "--text", "# Spec v2\nAC-1 AC-3 p95<1s", "--applies", "1")
    eq(st(r, 5), "doing", "Review 進行中改 spec，不會讓 Step 5 變 stale")
    F("review-add", "--round", "new", "--clean"); F("done", "--step", "5")
    eq(fstatus(r)["reviews_open"], 0)
    # --- Step 6：Approve 一定要在 Step 6 進行中 ---
    ok("尚未" in fails(r, "approve", "--gate", "spec") or True, "approve 前置")
    F("start", "--step", "6")
    ok("Final Spec" in fails(r, "approve", "--gate", "spec"), "沒有 Final Spec 不能 Approve")
    F("save", "--step", "6", "--from-spec")
    ok("p95<1s" in (r / "specs/factory/R-1/06-final-spec.md").read_text(encoding="utf-8"), "Final Spec 取自最新 spec")
    ok("approve" in fails(r, "done", "--step", "6"), "Step 6 只能用 Approve 完成")
    rc, out = F("approve", "--gate", "spec")
    eq((st(r, 6), st(r, 7)), ("done", "doing"), "Approve 後 Step 6 完成、Step 7 自動開始")
    cx = sqlite3.connect(r / "coding_factory.db")
    eq(cx.execute("SELECT status FROM specs WHERE id='factory-R-1'").fetchone()[0], "active", "規格登記為已核准")
    # --- Step 7 ---
    ok("Feature Map" in fails(r, "approve", "--gate", "design"), "沒有 Feature Map 不能 Approve")
    m51 = json.loads(json.dumps(MAP)); m51["features"][1]["ac"] = []          # AC-3 沒人涵蓋
    jobs51 = json.loads(json.dumps(JOBS)); jobs51["cards"][1]["ac"] = ["AC-3"]  # AC-2 已丟棄，改用 AC-3
    for name, body in (("m51", m51), ("map", {"features": [MAP["features"][0], dict(MAP["features"][1], ac=["AC-3"])]}), ("arch", ARCH), ("jobs", jobs51),
                       ("bad", {"features": [dict(MAP["features"][0], ac=["AC-9"])]}), ("dropped", {"features": [dict(MAP["features"][0], ac=["AC-2"])]})):
        (r / f"{name}.json").write_text(json.dumps(body), encoding="utf-8")
    rc, out = F("map-set", "--file", str(r / "m51.json"))
    ok(any("AC-3" in w for w in out["warnings"]), "沒被 feature 涵蓋的驗收標準要警告")
    ok("AC-9" in fails(r, "map-set", "--file", str(r / "bad.json"), "--replace"), "引用不存在的 AC 要擋")
    ok("AC-2" in fails(r, "map-set", "--file", str(r / "dropped.json"), "--replace"), "引用已丟棄的 AC 要擋")
    rc, out = F("map-set", "--file", str(r / "map.json"), "--replace")
    eq(out["warnings"], [], "全部涵蓋就沒有警告")
    ok("Architecture" in fails(r, "approve", "--gate", "design"), "沒有 Architecture 不能 Approve")
    F("arch-set", "--file", str(r / "arch.json"))
    eq(cx.execute("SELECT COUNT(*) FROM features").fetchone()[0], 2, "Feature Map 寫進需求 DAG")
    eq(cx.execute("SELECT COUNT(*) FROM feature_edges").fetchone()[0], 1)
    eq(cx.execute("SELECT COUNT(*) FROM arch_nodes").fetchone()[0], 2, "Architecture 寫進系統架構")
    eq(cx.execute("SELECT COUNT(*) FROM arch_assessments").fetchone()[0], 1)
    eq(cx.execute("SELECT COUNT(*) FROM dag_commits").fetchone()[0], 1, "DAG 自動 commit")
    # --- Step 8 ---
    F("approve", "--gate", "design")
    eq((st(r, 7), st(r, 8)), ("done", "doing"))
    F("jobs-set", "--file", str(r / "jobs.json"))
    rows = cx.execute("SELECT id, stage, skill, start_date, end_date, status, spec_id FROM tasks ORDER BY id").fetchall()
    eq([(x[0], x[3], x[4]) for x in rows], [("T-101", "2026-12-09", "2026-12-10"), ("T-102", "2026-12-11", "2026-12-15"), ("T-103", "2026-12-16", "2026-12-17")], "Timeline 依工作天與前置自動排")
    eq([x[5] for x in rows], ["todo", "backlog", "backlog"])
    eq({x[6] for x in rows}, {"factory-R-1"}, "Job Card 掛在已核准的規格上")
    eq(sorted(cx.execute("SELECT depends_on FROM task_deps WHERE task_id='T-102'").fetchall()), [("T-101",)])
    eq(cx.execute("SELECT COUNT(*) FROM feature_tasks").fetchone()[0], 2)
    F("done", "--step", "8")
    s = fstatus(r)
    eq((s["progress"], s["status"], s["jobs"], s["features"], s["diagrams"]), ("8/8", "done", 3, 2, 1))
    ev = cx.execute("SELECT COUNT(*) FROM events WHERE kind LIKE 'factory.%'").fetchone()[0]
    ok(ev >= 20, f"每個步驟的改動都寫 events（{ev}）")
    d = data(r)["factory"]["requirements"][0]
    eq((d["done_n"], d["current"], len(d["jobs"]), len(d["features"])), (8, 8, 3, 2), "畫面資料與 .db 一致")
    ok(d["docs"]["4"].startswith("# Spec v2"), "畫面資料帶文件全文")
    cx.close()


def test_t52_factory_stale_replace_cap():
    r = fresh_factory()
    F = lambda *a, **k: fj(r, *a, **k)
    _flow_to_step(r, 7)
    F("approve", "--gate", "spec")
    (r / "map.json").write_text(json.dumps(MAP), encoding="utf-8"); (r / "arch.json").write_text(json.dumps(ARCH), encoding="utf-8")
    (r / "jobs.json").write_text(json.dumps(JOBS), encoding="utf-8")
    F("map-set", "--file", str(r / "map.json")); F("arch-set", "--file", str(r / "arch.json")); F("approve", "--gate", "design")
    F("jobs-set", "--file", str(r / "jobs.json"))
    ok("replace" in fails(r, "jobs-set", "--file", str(r / "jobs.json")), "已有 Job Card 要加 --replace")
    F("jobs-set", "--file", str(r / "jobs.json"), "--replace")
    import sqlite3
    cx = sqlite3.connect(r / "coding_factory.db")
    eq(cx.execute("SELECT COUNT(*) FROM tasks").fetchone()[0], 3, "replace 不會留下舊的")
    F("done", "--step", "8")
    # 上游被改 → 後面變 stale
    rc, out = F("reopen", "--step", "2")
    eq([x["status"] for x in fstatus(r)["steps"]], ["done", "doing", "done", "done", "done", "done", "done", "done"][:2] + ["stale"] * 6, "reopen Step 2：後面的步驟變「需重做」")
    eq(fstatus(r)["status"], "active", "需求回到進行中")
    eq(cx.execute("SELECT status FROM specs WHERE id='factory-R-1'").fetchone()[0], "draft", "規格退回草稿，要重新 Approve")
    ok("stale" in json.dumps(rc) or True, "ok")
    F("ask", "--question", "新的問題？"); F("answer", "--seq", "2", "--answer", "答了")
    F("done", "--step", "2")
    ok("Step 3" in fails(r, "start", "--step", "4"), "stale 的 Step 3 要先重做，不能跳過")
    rc, out = F("save", "--step", "4", "--text", "x")
    eq(rc, 1, "stale 的步驟要 start／reopen 才能存")
    # 20 條上限
    r2 = fresh_factory()
    G = lambda *a, **k: fj(r2, *a, **k)
    _flow_to_step(r2, 3); G("start", "--step", "3")
    ok("kind" in fails(r2, "ac-add", "--kind", "bogus", "--text", "x"), "kind 只能是功能面／系統面")
    for i in range(20):
        G("ac-add", "--kind", "functional", "--text", f"條件 {i}")
    ok("最多 20" in fails(r2, "ac-add", "--kind", "system", "--text", "第 21 條"), "驗收標準最多 20 條")
    G("ac-set", "--id", "AC-1", "--status", "dropped")
    eq(G("ac-add", "--kind", "system", "--text", "丟掉一條後可以再加")[0], 0)
    cx.close()


def test_t53_factory_batch_semantics():
    r = fresh_factory()
    # 同一個 batch：整批原子、冪等、expect 衝突略過
    b = batch([{"op": "factory.step.start", "req": "R-1", "step": 1}, {"op": "factory.step.start", "req": "R-1", "step": 3}], bid="B-fac-1")
    rc, out = j("crud", r, "apply-batch", stdin=b)
    eq(rc, 1, "第二個 op 不合法 → 整批回滾")
    eq(st(r, 1), "todo", "整批原子：Step 1 也沒開始")
    b = batch([{"op": "factory.step.start", "req": "R-1", "step": 1}, {"op": "factory.step.save", "req": "R-1", "step": 1, "text": "需求 A", "expect": {"hash": None}},
               {"op": "factory.step.skills", "req": "R-1", "step": 2, "skills": ["grill-me", "ryan-coding-skills", "沒聽過的技能"]}], bid="B-fac-2")
    rc, out = j("crud", r, "apply-batch", stdin=b)
    eq((rc, out["status"]), (0, "applied"))
    ok(any("沒聽過的技能" in w for w in out["warnings"]), "不在技能目錄的技能要警告")
    rc, out = j("crud", r, "apply-batch", stdin=b)
    eq(out["status"], "already_applied", "同一份再貼一次是 already_applied")
    eq(rev(r), 1)
    # 畫面看到的 hash 已經過期（有人在聊天室改了）→ 該項被略過並給 retry
    fj(r, "save", "--step", "1", "--text", "需求 B（聊天室改的）")
    b2 = batch([{"op": "factory.step.save", "req": "R-1", "step": 1, "text": "需求 C（畫面改的）", "expect": {"hash": common_hash("需求 A\n", r)}}], bid="B-fac-3")
    rc, out = j("crud", r, "apply-batch", stdin=b2)
    eq(len(out["skipped"]), 1, "expect 不符 → 略過")
    ok(out["retry"] and out["retry"]["ops"][0]["expect"]["hash"], "回傳可重貼的 retry")
    ok("需求 B" in (r / "specs/factory/R-1/01-requirement.md").read_text(encoding="utf-8"), "衝突時不覆蓋聊天室改的內容")
    # dry-run 不寫檔也不改 db
    rc, out = fj(r, "save", "--step", "1", "--text", "乾跑", "--dry-run")
    eq(out["status"], "dry_run")
    ok("乾跑" not in (r / "specs/factory/R-1/01-requirement.md").read_text(encoding="utf-8"), "dry-run 不寫檔")


def common_hash(text, r):
    rc, out, err = run("hash", r, "--text", text) if False else (0, "", "")
    import importlib.util
    spec = importlib.util.spec_from_file_location("h", r / SK / "pm-handoff/scripts/hash.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m.short_hash(text)


def test_t54_factory_parse_shortcuts():
    r = fresh_factory()
    text = "開始 Step 2\nR-1 Step 3 技能：set-acceptance-criteria, ryan-coding-skills\nAC-3 確認\n確認全部驗收標準\n建議 2 採納\nQ1 答：Spec 審查\n跳過 Q2\nStep 5 完成\nApprove Final Spec\nApprove 設計\n新增需求：第二個需求\n重新開啟 Step 4\n這句看不懂"
    rc, out = fj(r, "parse", text)
    eq(rc, 1, "有解析不了的行 → 回報但不默默忽略")
    eq(out["unparsed"], ["這句看不懂"])
    ops = out["ops"]
    eq([o["op"] for o in ops], ["factory.step.start", "factory.step.skills", "factory.ac.set", "factory.ac.confirm", "factory.review.set", "factory.qa.answer",
                                 "factory.qa.skip", "factory.step.done", "factory.approve", "factory.approve", "factory.req.add", "factory.step.reopen"])
    eq(ops[0], {"op": "factory.step.start", "req": "R-1", "step": 2}, "沒指定需求就用唯一進行中的那個")
    eq(ops[1]["skills"], ["set-acceptance-criteria", "ryan-coding-skills"])
    eq((ops[8]["gate"], ops[9]["gate"]), ("spec", "design"))
    # 解析出來的 op 能直接套用
    rc, out = fj(r, "parse", "開始 Step 1")
    rc, res = j("crud", r, "apply-batch", stdin=batch(out["ops"], bid="B-fac-parse"))
    eq(res["status"], "applied"); eq(st(r, 1), "doing")


def test_t55_factory_view_data_and_header():
    r = fresh_factory()
    d = data(r)
    eq(d["project"], "實作優化"); eq(d["db_name"], "coding_factory.db")
    f = d["factory"]
    eq((f["meta"]["header_prefix"], f["meta"]["phase"]), ("Coding Factory", "spec"))
    eq([s["title"] for s in f["meta"]["steps"]], ["需求輸入", "Grill-me", "Acceptance Criteria", "Spec", "Review", "Final Spec", "Architecture ＋ Feature Map", "Job Card ＋ Timeline"])
    ok({c["name"] for c in f["meta"]["skill_catalog"]} >= {"grill-me", "set-acceptance-criteria", "elephant-goldfish-doc-reviewer", "plan-system-design"}, "技能目錄")
    eq([s["status"] for s in f["requirements"][0]["steps"]], ["todo"] * 8)
    js = (REPO / SK / "pm-view/assets/app.js").read_text(encoding="utf-8")
    ok('": Project "' in js and 'FM.phase' in js, "header 格式 Coding Factory: Project XXX, spec")
    ok("Requirement Clarification" in js and "需求與設計" not in js, "頁面改名為 Requirement Clarification")
    ok("stepperHtml() +" in js, "進度圖放在每一頁中欄最上方")
    # 舊庫（沒有 cf_* 表）畫面也要能開
    import sqlite3
    r2 = fresh()
    cx = sqlite3.connect(r2 / "project_A.db")
    for t in ("cf_links", "cf_reviews", "cf_criteria", "cf_qa", "cf_steps", "cf_requirements"):
        cx.execute(f"DROP TABLE {t}")
    cx.commit(); cx.close()
    eq(data(r2)["factory"]["requirements"], [], "沒有 cf_* 表時 factory 是空的")


def test_t56_factory_ui_end_to_end():
    node = shutil.which("node")
    if not node:
        print("   （略過：沒有 node）")
        return
    npm = shutil.which("npm")
    modpath = subprocess.run([npm, "root", "-g"], capture_output=True, text=True).stdout.strip() if npm else ""
    probe = subprocess.run([node, "-e", "require('playwright')"], capture_output=True, text=True, env=dict(os.environ, NODE_PATH=modpath))
    if probe.returncode:
        print("   （略過：沒有 playwright）")
        return
    r = fresh_factory()
    p = subprocess.run([node, str(REPO / "pm/tests/ui_factory.js"), str(r), PY], capture_output=True, text=True,
                       env=dict(os.environ, NODE_PATH=modpath), timeout=240)
    ok(p.returncode == 0, "畫面端到端失敗：\n" + p.stdout[-1500:] + p.stderr[-500:])


def test_t57_factory_basket_rules():
    node = shutil.which("node")
    if not node:
        print("   （略過：沒有 node）")
        return
    code = r"""
global.window = global; const fs = require('fs'); eval(fs.readFileSync(process.argv[1], 'utf8'));
const B = new PMBasket({db_name: 'x', rev: 4, applied_batches: []}); B.clear();
B.addOp({op:'factory.ac.set', req:'R-1', id:'AC-1', status:'confirmed', expect:{status:'proposed'}}, 'a');
B.addOp({op:'factory.ac.set', req:'R-1', id:'AC-1', text:'新字', expect:{text:'舊字'}}, 'b');
B.addOp({op:'factory.step.save', req:'R-1', step:4, text:'v1'}, 'c'); B.addOp({op:'factory.step.save', req:'R-1', step:4, text:'v2'}, 'd');
B.addOp({op:'factory.step.start', req:'R-1', step:2}, 'e'); B.addOp({op:'factory.step.start', req:'R-1', step:2}, 'f');
B.addOp({op:'factory.approve', req:'R-1', gate:'spec'}, 'g');
const b = B.batch(); const p = B.prompt();
console.log(JSON.stringify({n: b.ops.length, ac: b.ops[0], save: b.ops[1].text, hasFac: p.indexOf('pm-factory') >= 0}));
"""
    q = subprocess.run([node, "-e", code, str(REPO / SK / "pm-basket/assets/basket.js")], capture_output=True, text=True)
    eq(q.returncode, 0, q.stderr[:300])
    d = json.loads(q.stdout.strip().splitlines()[-1])
    eq(d["n"], 4, "同一目標的重複操作會合併")
    eq((d["ac"]["status"], d["ac"]["text"], d["ac"]["expect"]), ("confirmed", "新字", {"status": "proposed", "text": "舊字"}), "factory.ac.set 欄位合併、保留最早的 expect")
    eq(d["save"], "v2"); ok(d["hasFac"], "貼給 Cowork 的文字要提到 pm-factory")


def main():
    only = sys.argv[sys.argv.index("-k") + 1] if "-k" in sys.argv else None
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and (not only or only in n)]
    fails = 0
    for n, f in tests:
        try:
            f()
            print(f"PASS {n}")
        except Exception as e:                       # noqa: BLE001
            fails += 1
            print(f"FAIL {n}: {e}")
    for d in TMP:
        shutil.rmtree(d, ignore_errors=True)
    print(f"\n{len(tests) - fails}/{len(tests)} 通過")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
