/* app.js — 9 頁唯讀畫面。資料來自內嵌的 #pm-data；所有修改只會進指令籃（basket.js）。 */
(function () {
  "use strict";
  var D = JSON.parse(document.getElementById("pm-data").textContent);
  var B = new window.PMBasket({ db_name: D.db_name, rev: D.rev, applied_batches: D.applied_batches });
  var PAGES = [["main", "總覽"], ["timeline", "時程"], ["dag", "需求 DAG"], ["sdd", "SDD 訪談"], ["spec", "規格與任務"], ["arch", "架構"], ["dreaming", "Dreaming"], ["handoff", "交接"], ["report", "報告"]];
  var STATUS = { backlog: "待規劃", todo: "待辦", doing: "進行中", review: "審查", done: "完成" };
  var STAGES = ["需求", "設計", "開發", "Refactor", "測試", "驗證"];
  var S = { dagSel: null, archSel: null, handScn: "task", handChecked: null, drawer: false, tab: {} };
  var $page = document.getElementById("page"), $nav = document.getElementById("nav"), $over = document.getElementById("over");

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function A(name, p) { return 'data-act="' + name + '"' + (p === undefined ? "" : ' data-p="' + esc(JSON.stringify(p)) + '"'); }
  function chip(t, k) { return '<span class="chip ' + (k || "") + '">' + esc(t) + "</span>"; }
  function bar(p, cls) { return '<div class="bar ' + (cls || "") + '"><i style="width:' + Math.max(0, Math.min(100, p)) + '%"></i></div>'; }
  function stChip(s) { return chip(STATUS[s] || s, { done: "ok", doing: "acc", review: "warn" }[s] || ""); }
  function byId(list, id) { for (var i = 0; i < list.length; i++) if (list[i].id === id) return list[i]; return null; }
  function task(id) { return byId(D.tasks, id); }
  function md(s) { return String(s || "").slice(5); }
  function toast(t) { var e = document.createElement("div"); e.className = "toast"; e.textContent = t; document.body.appendChild(e); setTimeout(function () { e.remove(); }, 1800); }
  function add(op, label) { var r = B.addOp(op, label); toast(r === "cancelled" ? "已抵銷籃子裡相反的操作" : r === "merged" ? "已合併到籃子" : "已加入指令籃"); }

  // 籃子裡尚未套用的 task.set / shift，疊在畫面上顯示
  function pend(id) { var o = {}, any = false; B.ops().forEach(function (x) { if (x.id === id && (x.op === "task.set" || x.op === "task.shift")) { any = true; if (x.op === "task.set") for (var k in x) if (!/^(op|id|expect|_label)$/.test(k)) o[k] = x[k]; } }); return any ? o : null; }
  function tv(t) { var p = pend(t.id), c = {}, k; for (k in t) c[k] = t[k]; if (p) for (k in p) c[k] = p[k]; c._pend = !!p; return c; }

  // ---------- 小型表單 modal ----------
  function closeModal() { $over.innerHTML = ""; draw(); }
  function form(title, fields, submit, extra) {
    var h = '<div class="modal-bg"><div class="modal"><h3 style="margin-top:0">' + esc(title) + "</h3>" + (extra || "");
    fields.forEach(function (f) {
      h += '<label class="f">' + esc(f.label) + "</label>";
      if (f.type === "select") h += '<select name="' + f.k + '">' + f.options.map(function (o) { var v = o.v !== undefined ? o.v : o, l = o.l !== undefined ? o.l : o; return '<option value="' + esc(v) + '"' + (String(v) === String(f.value) ? " selected" : "") + ">" + esc(l) + "</option>"; }).join("") + "</select>";
      else if (f.type === "textarea") h += '<textarea name="' + f.k + '">' + esc(f.value || "") + "</textarea>";
      else h += '<input name="' + f.k + '" type="' + (f.type || "text") + '" value="' + esc(f.value == null ? "" : f.value) + '"' + (f.ph ? ' placeholder="' + esc(f.ph) + '"' : "") + ' style="width:100%">';
    });
    h += '<div class="row" style="margin-top:14px"><span class="sp"></span><button data-m="cancel">取消</button><button class="pri" data-m="ok">' + esc((extra && extra.btn) || "加入指令籃") + "</button></div></div></div>";
    $over.innerHTML = h;
    var root = $over.firstChild;
    root.addEventListener("click", function (e) {
      var m = e.target.getAttribute && e.target.getAttribute("data-m");
      if (e.target === root || m === "cancel") return closeModal();
      if (m === "ok") { var v = {}; fields.forEach(function (f) { var el = root.querySelector('[name="' + f.k + '"]'); v[f.k] = el ? el.value : ""; }); if (submit(v) !== false) closeModal(); }
    });
  }

  // ---------- 任務 modal ----------
  function taskModal(id) {
    var t = tv(task(id)), o = task(id), deps = o.deps || [];
    var others = D.tasks.filter(function (x) { return x.id !== id; });
    var h = '<div class="modal-bg"><div class="modal"><div class="row sb"><h3 style="margin:0">' + esc(id) + " " + esc(o.title) + "</h3><button class=ghost data-m=cancel>✕</button></div>" +
      '<div class="row small mute" style="margin:4px 0 8px">' + stChip(o.status) + chip(o.stage) + chip((o.start_date ? md(o.start_date) : "—") + " ~ " + (o.end_date ? md(o.end_date) : "—")) + (o.owner ? chip(o.owner) : "") + (o.approval !== "none" ? chip("核准：" + o.approval, o.approval === "pending" ? "warn" : "ok") : "") + (o.handoff_state !== "none" ? chip("交接 " + o.handoff_state + (o.handoff_to ? "→" + o.handoff_to : "")) : "") + "</div>" +
      (o.note ? '<div class="small mute">' + esc(o.note) + "</div>" : "") +
      '<div class="small">前置：' + (deps.length ? deps.map(function (d) { return chip(d) + ' <button class="sm ghost" data-rm="' + d + '" title="移除前置">✕</button>'; }).join(" ") : "無") + "</div>" +
      '<div class="grid" style="grid-template-columns:1fr 1fr;gap:6px 10px">' +
      fld("status", "狀態", "select", t.status, Object.keys(STATUS).map(function (k) { return { v: k, l: STATUS[k] }; })) + fld("pct", "進度 %", "number", t.pct) +
      fld("stage", "階段", "select", t.stage, STAGES) + fld("owner", "負責人", "text", t.owner || "") +
      fld("start_date", "開始", "date", t.start_date || "") + fld("end_date", "結束", "date", t.end_date || "") +
      fld("approval", "核准", "select", t.approval, ["none", "pending", "approved"]) + fld("title", "標題", "text", t.title) + "</div>" +
      '<div class="row" style="margin-top:12px"><button class=pri data-m=save>儲存修改</button>' +
      '<select data-sel=dep><option value="">＋前置任務…</option>' + others.map(function (x) { return '<option value="' + x.id + '">' + x.id + " " + esc(x.title) + "</option>"; }).join("") + "</select>" +
      "</div>" +
      '<div class="row" style="margin-top:8px">延後 <input data-days type="number" value="1" style="width:60px"> 工作天 <button data-m=shift>延後（連動後續）</button><button data-m=early>提前</button><span class=sp></span>' +
      (o.handoff_state === "pending" ? '<button data-m=confirm>確認交接</button>' : "") + '<button data-m=remove style="color:var(--bad)">刪除</button></div></div></div>';
    $over.innerHTML = h;
    var root = $over.firstChild;
    function fld(k, label, type, val, opts) {
      var c = '<div><label class="f">' + label + "</label>";
      if (type === "select") c += '<select name="' + k + '" style="width:100%">' + opts.map(function (x) { var v = x.v || x, l = x.l || x; return '<option value="' + v + '"' + (v === val ? " selected" : "") + ">" + l + "</option>"; }).join("") + "</select>";
      else c += '<input name="' + k + '" type="' + type + '" value="' + esc(val) + '" style="width:100%">';
      return c + "</div>";
    }
    root.addEventListener("change", function (e) { if (e.target.getAttribute("data-sel") === "dep" && e.target.value) { add({ op: "dep.add", task: id, after: e.target.value }, id + " 前置 + " + e.target.value); closeModal(); } });
    root.addEventListener("click", function (e) {
      var m = e.target.getAttribute && e.target.getAttribute("data-m"), rm = e.target.getAttribute && e.target.getAttribute("data-rm");
      if (e.target === root || m === "cancel") return closeModal();
      if (rm) { add({ op: "dep.remove", task: id, after: rm }, id + " 前置 − " + rm); return closeModal(); }
      var days = parseInt(root.querySelector("[data-days]").value, 10) || 0;
      if (m === "shift" || m === "early") { add({ op: "task.shift", id: id, days: m === "shift" ? days : -days }, id + (m === "shift" ? " 延後 " : " 提前 ") + days + " 工作天"); return closeModal(); }
      if (m === "remove") { add({ op: "task.remove", id: id, confirm: true }, "刪除 " + id); return closeModal(); }
      if (m === "confirm") { add({ op: "handoff.confirm", id: id }, id + " 確認交接"); return closeModal(); }
      if (m === "save") {
        var op = { op: "task.set", id: id, expect: {} }, n = 0, parts = [];
        ["status", "pct", "stage", "owner", "start_date", "end_date", "approval", "title"].forEach(function (k) {
          var el = root.querySelector('[name="' + k + '"]'), v = el.value; if (k === "pct") v = parseInt(v, 10) || 0; if (v === "" && /date|owner/.test(k)) v = null;
          if (String(v == null ? "" : v) !== String(o[k] == null ? "" : o[k])) { op[k] = v; op.expect[k] = o[k]; n++; parts.push(k + "=" + v); }
        });
        if (!n) { closeModal(); return toast("沒有變更"); }
        add(op, id + "：" + parts.join("、")); closeModal();
      }
    });
  }
  function newTaskModal() {
    form("新增任務", [{ k: "title", label: "標題" }, { k: "stage", label: "階段", type: "select", options: STAGES, value: "開發" }, { k: "owner", label: "負責人" }, { k: "start_date", label: "開始", type: "date" }, { k: "end_date", label: "結束", type: "date" }, { k: "after", label: "前置任務（逗號分隔，可留空）", ph: "T-105,T-106" }], function (v) {
      if (!v.title) { toast("請填標題"); return false; }
      var o = { op: "task.add", title: v.title, stage: v.stage }; if (v.owner) o.owner = v.owner; if (v.start_date) o.start_date = v.start_date; if (v.end_date) o.end_date = v.end_date;
      var af = v.after.split(/[,，\s]+/).filter(Boolean); if (af.length) o.after = af;
      add(o, "新增任務 " + v.title);
    });
  }

  // ---------- 頁面：總覽 ----------
  function pgMain() {
    var k = D.report.kpi, h = '<div class="grid g4">' +
      kpi(k.completion + "%", "整體完成度（" + (k.method === "average" ? "平均" : k.method) + "）") + kpi(k.done + " / " + k.total, "完成任務 · " + k.review + " 件審查中") +
      kpi(k.expected_finish || "—", "預計完成日" + (k.on_track ? "（準時）" : "（落後）")) + kpi(k.risks, "風險提醒") + "</div>";
    h += '<div class="card" style="margin-top:12px"><h3>各階段進度</h3><div class="grid g4">' + D.report.stages.map(function (s) { return "<div><div class='row sb small'><span>" + esc(s.stage) + "</span><span>" + s.pct + "%（" + s.n + "）</span></div>" + bar(s.pct, s.pct === 100 ? "ok" : "") + "</div>"; }).join("") + "</div></div>";
    if (D.report.risks.length) h += '<div class="card" style="margin-top:12px"><h3>風險</h3>' + D.report.risks.map(function (r) { return '<div class="small">⚠ <b>' + esc(r.title) + "</b> — " + esc(r.detail) + "</div>"; }).join("") + "</div>";
    h += '<div class="row" style="margin:14px 0 8px"><h3 style="margin:0">看板</h3><span class=sp></span><button ' + A("newtask") + ">＋ 新增任務</button></div><div class=kanban>";
    Object.keys(STATUS).forEach(function (st) {
      var L = D.tasks.map(tv).filter(function (t) { return t.status === st; });
      h += '<div class=col><h4>' + STATUS[st] + "（" + L.length + "）</h4>" + L.map(function (t) {
        return '<div class="task' + (t._pend ? " pend" : "") + '" ' + A("task", t.id) + '><div class=id>' + t.id + " · " + esc(t.stage) + (t.approval === "pending" ? " · 等核准" : "") + '</div><div class=t>' + esc(t.title) + "</div>" + bar(t.pct, t.pct === 100 ? "ok" : "") +
          '<div class="row small mute" style="margin-top:4px">' + (t.owner ? esc(t.owner) : "未指派") + '<span class=sp></span>' + (t.end_date ? md(t.end_date) : "") + (t._pend ? " ✎" : "") + "</div></div>";
      }).join("") + "</div>";
    });
    return h + "</div>";
    function kpi(v, l) { return '<div class="card kpi"><div class=v>' + esc(v) + '</div><div class=l>' + esc(l) + "</div></div>"; }
  }

  // ---------- 頁面：時程 ----------
  function dnum(s) { var p = s.split("-"); return Math.round(Date.UTC(+p[0], +p[1] - 1, +p[2]) / 864e5); }
  function pgTimeline() {
    var T = D.tasks.filter(function (t) { return t.start_date && t.end_date; });
    if (!T.length) return '<div class=empty>沒有排定日期的任務</div>';
    var mn = Math.min.apply(null, T.map(function (t) { return dnum(t.start_date); }).concat([dnum(D.today)])) - 2, mx = Math.max.apply(null, T.map(function (t) { return dnum(t.end_date); })) + 3, W = 26, n = mx - mn + 1;
    var h = '<div class="gantt"><div style="min-width:' + (210 + n * W) + 'px"><div class=head><div class=lab style="height:34px;line-height:34px">任務</div><div style="display:flex">';
    for (var i = 0; i < n; i++) { var dt = new Date((mn + i) * 864e5), wd = dt.getUTCDay(); h += '<div class="d' + (wd === 0 || wd === 6 ? " we" : "") + '" style="width:' + W + 'px">' + (dt.getUTCDate() === 1 || i === 0 ? (dt.getUTCMonth() + 1) + "月<br>" : "") + dt.getUTCDate() + "</div>"; }
    h += "</div></div>";
    STAGES.forEach(function (st) {
      T.filter(function (t) { return t.stage === st; }).forEach(function (o) {
        var t = tv(o), a = dnum(o.start_date) - mn, b = dnum(o.end_date) - mn + 1;
        h += '<div class=g-row><div class=lab title="' + esc(o.title) + '">' + o.id + " " + esc(o.title) + '</div><div class=cells style="width:' + n * W + 'px"><div class="bar2 ' + o.status + '" style="left:' + a * W + "px;width:" + (b - a) * W + 'px" ' + A("task", o.id) + "><i style='width:" + t.pct + "%'></i></div>" +
          '<div class=today-line style="left:' + (dnum(D.today) - mn) * W + 'px"></div></div></div>';
      });
    });
    return '<div class="small mute" style="margin-bottom:8px">紅線＝今天（' + D.today + "）。點長條可修改或延後；延後會連動後續任務。</div>" + h + "</div></div>";
  }

  // ---------- 頁面：DAG ----------
  var NW = 236, NH = 62;
  function pgDag() {
    var G = D.dag, F = G.features, crit = {}, cp = G.critical_path.path || [];
    for (var i = 0; i + 1 < cp.length; i++) crit[cp[i] + ">" + cp[i + 1]] = 1;
    var W = 0, H = 0, pos = {}; F.forEach(function (f) { pos[f.id] = f.layout; W = Math.max(W, f.layout.x + NW + 40); H = Math.max(H, f.layout.y + NH + 40); });
    var svg = '<svg width="' + W + '" height="' + H + '">';
    G.edges.forEach(function (e) {
      var a = pos[e[0]], b = pos[e[1]]; if (!a || !b) return;
      var x1 = a.x + NW, y1 = a.y + NH / 2, x2 = b.x, y2 = b.y + NH / 2, m = x1 + Math.max(12, (x2 - x1) / 2);
      svg += '<path class="edge' + (crit[e[0] + ">" + e[1]] ? " crit" : "") + '" d="M' + x1 + " " + y1 + " H" + m + " V" + y2 + " H" + (x2 - 6) + '"/><path d="M' + (x2 - 7) + " " + (y2 - 4) + " L" + x2 + " " + y2 + " L" + (x2 - 7) + " " + (y2 + 4) + '" class="edge' + (crit[e[0] + ">" + e[1]] ? " crit" : "") + '"/>';
    });
    svg += "</svg>";
    var nodes = F.map(function (f) { var on = cp.indexOf(f.id) >= 0; return '<div class="node ' + f.status + (on ? " crit" : "") + (S.dagSel === f.id ? " sel" : "") + '" style="left:' + f.layout.x + "px;top:" + f.layout.y + 'px" ' + A("dagsel", f.id) + '><div class=n>' + f.id + " · " + (STATUS[f.status] || f.status) + (f.blocked_by.length && f.status !== "done" ? " · 被擋" : "") + '</div><div class=t>' + esc(f.title) + "</div></div>"; }).join("");
    var h = '<div class="row" style="margin-bottom:8px">' + chip("HEAD " + (G.head || "—")) + (G.dirty ? chip("有未 commit 的變更", "warn") : chip("已 commit", "ok")) + chip("關鍵路徑 " + cp.join(" → ") + "（權重 " + G.critical_path.weight + "）", "warn") +
      '<span class=sp></span><button ' + A("addfeat") + ">＋ 需求</button><button " + A("dagcommit") + ">commit</button><button " + A("dagtag") + ">打 tag</button><button " + A("dagrestore") + ">還原版本</button></div>";
    h += '<div class=dagwrap style="height:' + Math.min(H + 4, 520) + 'px">' + svg + nodes + '<div style="width:' + W + "px;height:" + H + 'px"></div></div>';
    var sel = S.dagSel && byId(F, S.dagSel);
    if (sel) {
      h += '<div class="card" style="margin-top:12px"><div class="row sb"><h3 style="margin:0">' + sel.id + " " + esc(sel.title) + "</h3>" + stChip(sel.status) + "</div><div class='small mute'>" + esc(sel.summary || "") + "</div>" +
        '<div class="row small" style="margin-top:8px">上游：' + (sel.up.length ? sel.up.map(function (u) { return chip(u) + '<button class="sm ghost" ' + A("unlink", [u, sel.id]) + ">✕</button>"; }).join("") : "無") + "　下游：" + (sel.down.length ? sel.down.map(function (u) { return chip(u); }).join("") : "無") + "　任務：" + (sel.tasks.length ? sel.tasks.map(function (u) { return '<a href="javascript:void 0" ' + A("task", u) + ">" + u + "</a>"; }).join("、") : "無") + "</div>" +
        '<div class=row style="margin-top:8px"><button ' + A("featstatus", sel.id) + ">改狀態</button><button " + A("link", sel.id) + ">＋上游依賴</button><button " + A("sddstart", sel.id) + ">開 SDD 訪談</button><button " + A("featrm", sel.id) + ' style="color:var(--bad)">刪除</button></div></div>';
    } else h += '<div class="small mute" style="margin-top:8px">點節點看細節與修改。</div>';
    h += '<div class="grid g2" style="margin-top:12px"><div class=card><h3>版本</h3><table>' + G.versions.map(function (v) { return "<tr><td><b>" + esc(v.tag) + "</b>" + (v.current ? " " + chip("目前", "ok") : "") + "</td><td class=small>" + esc(v.at) + "</td><td class=small>" + v.nodes + " 節點 / " + v.edges + " 邊 · " + esc(v.stat) + "</td></tr>"; }).join("") + "</table></div>" +
      "<div class=card><h3>commit 歷史</h3><table>" + G.commits.slice().reverse().map(function (c) { return "<tr><td class=mono>" + c.id + "</td><td>" + esc(c.title) + (c.tag ? " " + chip(c.tag, "acc") : "") + '<div class="small mute">' + esc(c.who) + " · " + esc(c.stat) + "</div></td></tr>"; }).join("") + "</table></div></div>";
    return h;
  }

  // ---------- 頁面：SDD ----------
  function pgSdd() {
    var c = D.sdd.current;
    if (!c) return '<div class=empty>目前沒有進行中的訪談。到「需求 DAG」選一個需求，按「開 SDD 訪談」。</div>';
    var si = D.sdd.stages.indexOf(c.stage), h = '<div class="row">' + chip(c.id) + chip(c.feature.id + " " + c.feature.title, "acc") + chip(c.runner) + chip(c.status, c.status === "active" ? "ok" : "") + chip(c.workdir) + "</div>";
    h += '<div class="steps" style="margin:10px 0">' + D.sdd.stages.map(function (s, i) { return "<span class='" + (i < si ? "past" : i === si ? "cur" : "") + "'>" + s + "</span>"; }).join("") + '<button class=sm ' + A("sddstage", [c.id, D.sdd.stages[Math.min(si + 1, D.sdd.stages.length - 1)]]) + ">進到下一階段</button></div>";
    h += '<div class="grid g2"><div><div class=card><h3>問答（' + c.answered + " / " + c.q_total + "）</h3>" + c.questions.map(function (q) {
      return '<div class="q ' + (q.status === "open" ? "open" : "") + '"><div class="row sb small"><b>Q' + q.seq + "</b>" + chip(q.skill) + chip(q.status, q.status === "answered" ? "ok" : q.status === "open" ? "acc" : "") + "</div><div>" + esc(q.question) + "</div>" +
        (q.options && q.options.length ? '<div class="small mute">選項：' + q.options.map(esc).join(" ／ ") + "</div>" : "") +
        (q.status === "answered" ? '<div class="small" style="margin-top:4px">→ ' + esc(q.answer) + "</div>" : q.status === "open" ? '<div class=row style="margin-top:6px"><button class=sm ' + A("answer", [c.id, q.seq, q.question, q.options || []]) + ">回答</button><button class=sm " + A("skipq", [c.id, q.seq]) + ">略過</button></div>" : "") + "</div>";
    }).join("") + '<button class=sm ' + A("askq", c.id) + ">＋ 新問題</button></div>";
    h += '<div class=card style="margin-top:12px"><h3>草稿預覽（plan.md）</h3><pre>' + esc(c.plan_preview || "（還沒有內容）") + "</pre></div></div>";
    var kinds = { goal: "目標", decision: "已決定", open: "未決" };
    h += "<div><div class=card><h3>決策紀錄</h3>" + ["goal", "decision", "open"].map(function (k) { var L = c.items.filter(function (i) { return i.kind === k && i.status === "active"; }); return "<div class='small mute' style='margin-top:6px'>" + kinds[k] + "（" + L.length + "）</div>" + (L.map(function (i) { return "<div>• " + esc(i.text) + "</div>"; }).join("") || "<div class='small mute'>—</div>"); }).join("") + "</div>";
    h += '<div class=card style="margin-top:12px"><h3>子需求提案</h3>' + (c.proposals.length ? c.proposals.map(function (p) { return '<div class=item><div style="flex:1"><b>' + esc(p.temp_id) + " " + esc(p.title) + "</b> " + chip(p.status, p.status === "accepted" ? "ok" : p.status === "rejected" ? "bad" : "") + '<div class="small mute">' + esc(p.summary || "") + " · 上游 " + p.parent_ids.join("、") + "</div></div>" + (p.status === "proposed" ? "<button class=sm " + A("prop", [c.id, p.temp_id, "accept"]) + ">採用</button><button class=sm " + A("prop", [c.id, p.temp_id, "reject"]) + ">不要</button>" : "") + "</div>"; }).join("") : "<div class='small mute'>沒有提案</div>");
    var pv = c.preview;
    h += '<div class="small" style="margin-top:6px">已採用的提案會在結束時新增 ' + chip(pv.diff.nodes_added.length + " 節點") + chip(pv.diff.edges_added.length + " 邊") + (pv.cycle && pv.cycle.length ? chip("⚠ 會形成循環：" + pv.cycle.join("→"), "bad") : "") + '</div><div class=row style="margin-top:8px"><button class=pri ' + A("sddfinish", c.id) + ">結束訪談並寫入 DAG</button></div></div></div></div>";
    return h;
  }

  // ---------- 頁面：規格與任務 ----------
  function pgSpec() {
    var h = '<div class="card"><div class="row sb"><h3 style="margin:0">規格</h3><button class=sm ' + A("op", [{ op: "spec.sync" }, "掃描 specs/ 同步規格"]) + ">同步規格檔</button></div><table><tr><th>id</th><th>種類</th><th>狀態</th><th>版本</th><th>hash</th><th>任務</th><th></th></tr>" +
      D.specs.map(function (s) { return "<tr><td><b>" + esc(s.id) + "</b></td><td>" + s.kind + "</td><td>" + chip(s.status, s.status === "active" ? "ok" : "") + "</td><td>v" + s.version + "</td><td class=mono>" + esc(s.hash || "") + "</td><td class=small>" + (s.tasks.join("、") || "—") + "</td><td><button class=sm " + A("op", [{ op: "spec.expand", spec: s.id }, "請 Claude 展開 " + s.id + " 成任務草案"]) + ">展開任務</button></td></tr>"; }).join("") + "</table></div>";
    var ed = D.expand_draft;
    if (ed && ed.steps && ed.steps.length) h += '<div class="card" style="margin-top:12px"><div class="row sb"><h3 style="margin:0">任務草案：' + esc(ed.spec) + " → " + esc(ed.parent_task || "") + '</h3><button class="pri sm" ' + A("expandall") + ">全部加入籃子</button></div><div class='small mute'>" + esc(ed.note || "") + "</div><table>" + ed.steps.map(function (s, i) { return "<tr><td>" + (i + 1) + "</td><td>" + esc(s.title) + "</td><td>" + esc(s.stage) + "</td><td>" + s.workdays + " 天</td></tr>"; }).join("") + "</table></div>";
    h += '<div class="grid g2" style="margin-top:12px"><div class=card><h3>設計建議</h3>' + (D.advice.map(function (a) { return '<div class=item><div style="flex:1"><div class="small mute">' + esc(a.source_skill) + " · " + (a.task_id || a.spec_id || "") + "</div>" + esc(a.body) + "</div>" + (a.approved ? chip("已採用", "ok") : "<button class=sm " + A("op", [{ op: "advice.adopt", id: a.id }, "採用建議 #" + a.id]) + ">採用</button>") + "</div>"; }).join("") || "<div class=small>沒有建議</div>") + "</div>";
    h += "<div class=card><h3>訪談摘要（grill）</h3>" + (D.grill_summary.map(function (g) { return "<div class=small><b>" + esc(g.q) + "</b><br>" + esc(g.a) + "</div><hr style='border:0;border-top:1px solid var(--line)'>"; }).join("") || "<div class=small>—</div>") + "</div></div>";
    return h;
  }

  // ---------- 頁面：架構 ----------
  var KCOL = { self: "var(--acc)", infra: "var(--warn)", external: "var(--mute)" };
  function pgArch() {
    var R = D.arch, dg = R.diagrams, cur = byId(dg, S.archSel) || dg[0], h = "";
    if (cur) {
      h += '<div class="tabs">' + dg.map(function (d) { return "<button class='" + (d.id === cur.id ? "on" : "") + "' " + A("archsel", d.id) + ">" + esc(d.feature_id) + " v" + d.version + "</button>"; }).join("") + "</div>";
      var pos = {}, W = 0, H = 0; cur.nodes.forEach(function (n) { pos[n.id] = { x: 24 + n.col * 240, y: Math.max(14, n.y - 70) }; W = Math.max(W, pos[n.id].x + 200); H = Math.max(H, pos[n.id].y + 70); });
      var s = '<svg width="' + (W + 24) + '" height="' + (H + 16) + '" viewBox="0 0 ' + (W + 24) + " " + (H + 16) + '" style="max-width:100%;height:auto"><defs><marker id="ar" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0L8 4L0 8z" fill="currentColor"/></marker></defs>';
      cur.edges.forEach(function (e) { var a = pos[e.src], b = pos[e.dst]; if (!a || !b) return; var vert = Math.abs(a.x - b.x) < 10, both = cur.edges.some(function (o) { return o.src === e.dst && o.dst === e.src; }), off = both ? (e.src < e.dst ? -14 : 14) : 0, x1 = vert ? a.x + 95 + off : a.x + 190, y1 = vert ? (a.y < b.y ? a.y + 52 : a.y) : a.y + 26, x2 = vert ? b.x + 95 + off : b.x, y2 = vert ? (a.y < b.y ? b.y : b.y + 52) : b.y + 26;
        s += '<path d="M' + x1 + " " + y1 + " L" + x2 + " " + y2 + '" stroke="currentColor" fill="none" opacity=".6" marker-end="url(#ar)"' + (e.style === "dashed" ? ' stroke-dasharray="5 4"' : "") + "/>" + (e.label ? '<text x="' + ((x1 + x2) / 2 + (off ? off * 1.6 : 0)) + '" y="' + ((y1 + y2) / 2 - 4) + '" font-size="11" text-anchor="middle" fill="currentColor" opacity=".7">' + esc(e.label) + "</text>" : ""); });
      cur.nodes.forEach(function (n) { var p = pos[n.id]; s += '<g><rect x="' + p.x + '" y="' + p.y + '" width="190" height="52" rx="8" fill="var(--panel)" stroke="' + KCOL[n.kind] + '" stroke-width="1.6"/><text x="' + (p.x + 10) + '" y="' + (p.y + 21) + '" font-size="13" font-weight="600" fill="currentColor">' + esc(n.name) + '</text><text x="' + (p.x + 10) + '" y="' + (p.y + 39) + '" font-size="11" fill="currentColor" opacity=".65">' + esc(n.descr || "") + "</text></g>"; });
      h += '<div class=card style="overflow:auto;color:var(--ink)"><div class="row sb"><h3 style="margin:0">' + esc(cur.title) + '</h3><span>' + chip("自建", "acc") + chip("基礎設施", "warn") + chip("外部") + ' <button class=sm ' + A("op", [{ op: "arch.redraw", diagram: cur.id, skill: cur.skill || "diagram-design" }, "請 Claude 重畫 " + cur.id]) + ">重畫</button></span></div>" + s + "</svg></div>";
      var V = { ok: ["符合", "ok"], ok_optimize: ["可優化", "ok"], adjust: ["需調整", "warn"], gap: ["有缺口", "bad"] };
      h += '<div class=card style="margin-top:12px"><div class="row sb"><h3 style="margin:0">架構評估</h3><button class=sm ' + A("op", [{ op: "arch.reassess" }, "重新評估過期的項目"]) + ">重新評估過期項目</button></div>" + (cur.assessments.map(function (a) { return '<div class=item><div style="flex:1"><div class=row>' + chip(V[a.verdict][0], V[a.verdict][1]) + (a.stale ? chip("已過期", "warn") : "") + "<b>" + esc(a.feature_id) + " " + esc(a.ftitle || "") + "</b></div><div class='small'>" + esc(a.rationale) + "</div></div></div>"; }).join("") || "<div class=small>尚無評估</div>") + "</div>";
    }
    var pend = R.infra_updates.filter(function (u) { return u.status === "pending"; });
    h += '<div class="grid g2" style="margin-top:12px"><div class=card><div class="row sb"><h3 style="margin:0">基礎設施</h3><button class=sm ' + A("infrasync") + ">同步目錄檔</button></div>" + (R.last_sync ? "<div class='small mute'>上次同步：" + esc(R.last_sync.at) + "　" + esc(R.last_sync.summary) + "</div>" : "") + "<table>" + R.infra.map(function (i) { var u = pend.filter(function (x) { return x.component_id === i.id; })[0]; return "<tr><td>" + esc(i.name) + "</td><td>" + esc(i.version) + (u ? " → " + chip(u.new_version, "warn") : "") + "</td></tr>"; }).join("") + "</table>" +
      (pend.length ? '<div class=small style="margin-top:8px"><b>待套用更新（' + pend.length + "）</b></div>" + pend.map(function (u) { return '<div class=item><div style="flex:1">' + esc(u.name) + " → " + esc(u.new_version) + '<div class="small mute">' + esc(u.change_note || "") + "</div></div><button class=sm " + A("op", [{ op: "infra.apply", ids: [u.id] }, "套用 " + u.name + " " + u.new_version]) + ">套用</button><button class=sm " + A("op", [{ op: "infra.dismiss", ids: [u.id] }, "略過 " + u.name + " " + u.new_version]) + ">略過</button></div>"; }).join("") + "<button class=sm " + A("op", [{ op: "infra.apply" }, "套用全部基礎設施更新"]) + ">全部套用</button>" : "") + "</div>";
    h += "<div class=card><h3>技能與參考資產</h3>" + (R.assets.map(function (a) { return '<div class=item><div style="flex:1"><b>' + esc(a.name) + "</b> " + chip(a.kind) + '<div class="small mute">' + esc(a.path) + "</div></div><label class=small><input type=checkbox " + (a.mounted ? "checked " : "") + A("asset", [a.id, a.mounted, a.name]) + "> 掛載</label></div>"; }).join("") || "<div class=small>—</div>") + "</div></div>";
    return h;
  }

  // ---------- 頁面：Dreaming ----------
  function pgDream() {
    var R = D.dream, h = '<div class="grid g2">' + R.jobs.map(function (j) {
      return "<div class=card><div class='row sb'><h3 style='margin:0'>" + esc(j.name) + "</h3>" + chip(j.enabled ? "啟用中" : "停用", j.enabled ? "ok" : "") + "</div><div class='small mute'>" + esc(j.cron) + (j.next ? " · 下次 " + esc(j.next) : "") + "</div>" +
        (j.last ? "<div class=small style='margin-top:6px'>上次：" + esc(j.last.started_at) + " " + chip(j.last.status, j.last.status === "success" ? "ok" : "bad") + " " + esc(JSON.stringify(j.last.stats || {})) + "</div>" : "") +
        "<div class=row style='margin-top:8px'><button class=sm " + A("op", [{ op: "dream.run", job: j.id }, "請 Claude 跑 " + j.id]) + ">現在執行</button><button class=sm " + A("op", [{ op: "dream.job", id: j.id, enabled: j.enabled ? 0 : 1, expect: { enabled: j.enabled } }, (j.enabled ? "停用 " : "啟用 ") + j.id]) + ">" + (j.enabled ? "停用" : "啟用") + "</button></div></div>";
    }).join("") + "</div>";
    h += '<div class="card" style="margin-top:12px"><div class="row sb"><h3 style="margin:0">待審核（' + R.pending_reviews + "）</h3><button class=sm " + A("op", [{ op: "dream.sync" }, "掃描 dreaming/ 資料夾同步"]) + ">同步資料夾</button></div>" +
      (R.reviews.filter(function (r) { return r.status === "pending"; }).map(function (r) { return '<div class=item><div style="flex:1"><div class=row><b>' + esc(r.page_path) + "</b>" + chip(r.kind === "new" ? "新頁" : "更新") + chip("信心 " + r.confidence, r.confidence === "high" ? "ok" : r.confidence === "low" ? "bad" : "warn") + (r.conflict ? chip("與舊內容衝突", "bad") : "") + '</div><div class="small">' + esc(r.summary || "") + "</div></div><button class=sm " + A("approve", [r.id, r.conflict, r.page_path]) + ">核准</button><button class=sm " + A("reject", [r.id, r.page_path]) + ">退回</button></div>"; }).join("") || "<div class='small mute'>沒有待審核項目</div>") + "</div>";
    var d = R.domain;
    h += '<div class="grid g2" style="margin-top:12px"><div class=card><h3>領域知識</h3>' + (d ? "<div class=row><b>" + esc(d.name) + "</b> v" + d.version + chip(d.status, d.status === "approved" ? "ok" : "warn") + "</div>" + (R.domain_bullets.length ? "<ul class=small>" + R.domain_bullets.map(function (b) { return "<li>" + esc(b) + "</li>"; }).join("") + "</ul>" : "") + (d.status === "draft" ? "<button class=sm " + A("op", [{ op: "domain.approve", id: d.id }, "核准領域知識 v" + d.version]) + ">核准</button>" : "") : "<div class=small>尚無</div>") + "</div>";
    h += "<div class=card><h3>Wiki 頁面</h3><table>" + R.wiki_pages.map(function (w) { return "<tr><td>" + esc(w.title || w.path) + '</td><td class="small mute">' + esc(w.path) + "</td><td>v" + w.version + "</td></tr>"; }).join("") + "</table></div></div>";
    h += '<div class="card" style="margin-top:12px"><h3>筆記（' + R.notes.length + "）</h3><table>" + R.notes.map(function (n) { return "<tr><td>" + esc(n.day) + "</td><td>" + esc(n.title) + "</td><td>" + chip(n.source_kind) + "</td><td class=small>" + Object.keys(n.counts || {}).map(function (k) { return k + " " + n.counts[k]; }).join("、") + "</td><td>" + chip(n.status, n.status === "merged" ? "ok" : "") + "</td></tr>"; }).join("") + "</table></div>";
    return h;
  }

  // ---------- 頁面：交接 ----------
  function pgHandoff() {
    var H = D.handoff, sc = H.scenarios[S.handScn] || H.scenarios.task;
    if (!S.handChecked || S.handChecked.scn !== S.handScn) S.handChecked = { scn: S.handScn, ids: sc.items.map(function (i) { return i.id; }) };
    var h = '<div class="tabs">' + Object.keys(H.scenarios).map(function (k) { return "<button class='" + (k === S.handScn ? "on" : "") + "' " + A("scn", k) + ">" + esc(H.scenarios[k].label) + "</button>"; }).join("") + "</div>";
    h += '<div class="grid g2"><div class=card><h3>' + esc(sc.title) + '</h3><div class="small mute">' + esc(sc.sub) + "</div><div style='margin-top:8px'>" +
      sc.items.map(function (i) { return '<label class=item><input type=checkbox ' + (S.handChecked.ids.indexOf(i.id) >= 0 ? "checked " : "") + A("hchk", i.id) + '><div style="flex:1"><b>' + esc(i.title) + "</b> " + chip(i.chip) + '<div class="small mute">' + esc(i.desc) + "</div></div></label>"; }).join("") + "</div></div>";
    h += '<div><div class=card><h3>預覽（對方會看到）</h3>' + sc.preview.map(function (p) { return "<div>" + esc(p) + "</div>"; }).join("") + '</div><div class=card style="margin-top:12px"><h3>送出</h3><label class=f>收件人</label><select id=hto style="width:100%">' + H.receivers.map(function (r) { return '<option value="' + esc(r.id) + '">' + esc(r.label) + "</option>"; }).join("") + '</select><label class=f>附註</label><input id=hmsg style="width:100%" placeholder="給對方的一句話"><label class="f"><input type=checkbox id=hstack> 前一個還沒被確認，仍要連續送出（stack）</label><div class=row style="margin-top:10px"><button class=pri ' + A("hsend") + ">加入籃子（請 Claude 產生封包）</button></div></div></div></div>";
    var pending = D.tasks.filter(function (t) { return t.handoff_state === "pending"; });
    h += '<div class="grid g2" style="margin-top:12px"><div class=card><h3>等待確認的交接</h3>' + (pending.map(function (t) { return '<div class=item><div style="flex:1"><b>' + t.id + "</b> " + esc(t.title) + '<div class="small mute">→ ' + esc(t.handoff_to) + '</div></div><button class=sm ' + A("op", [{ op: "handoff.confirm", id: t.id }, t.id + " 確認交接"]) + ">確認</button></div>"; }).join("") || "<div class='small mute'>沒有</div>") + "</div>";
    h += "<div class=card><h3>封包紀錄</h3>" + (H.log.length ? "<table>" + H.log.slice(-10).reverse().map(function (e) { return "<tr><td class=mono>" + esc(e.id) + "</td><td>" + chip(e.dir === "out" ? "送出" : "收到", e.dir === "out" ? "acc" : "ok") + "</td><td class=small>" + esc(e.to || e.from) + "</td><td class=mono>" + esc((e.commit || "").slice(0, 8)) + "</td></tr>"; }).join("") + "</table>" : "<div class='small mute'>還沒有封包。第一次送出後會出現在這裡。</div>") + "</div></div>";
    return h;
  }

  // ---------- 頁面：報告 ----------
  function pgReport() {
    var R = D.report, k = R.kpi;
    var h = '<div class="row" style="margin-bottom:10px">' + chip("截至 " + R.as_of) + chip("完成度 " + k.completion + "%", "acc") + chip("預計 " + (k.expected_finish || "—"), k.on_track ? "ok" : "bad") + '<span class=sp></span><button ' + A("op", [{ op: "report.refresh" }, "重新產生報告"]) + ">重新產生報告</button><button " + A("op", [{ op: "view.refresh" }, "重建畫面"]) + ">重建畫面</button></div>";
    h += '<div class="grid g2"><div class=card><h3>風險</h3>' + (R.risks.map(function (r) { return '<div class=item><div style="flex:1"><b>' + esc(r.title) + '</b><div class="small mute">' + esc(r.detail) + "</div></div>" + chip(r.rule) + "</div>"; }).join("") || "<div class=small>沒有</div>") + "</div>";
    h += "<div class=card><h3>提醒</h3>" + (R.reminders.map(function (r) { return "<div class=small>• " + esc(r.text) + "</div>"; }).join("") || "<div class=small>沒有</div>") + "<h3 style='margin-top:12px'>下一步</h3>" + R.next.map(function (n) { return "<div class=small>→ " + esc(n) + "</div>"; }).join("") + "</div></div>";
    h += '<div class="card" style="margin-top:12px"><h3>最近的變更紀錄</h3>' + (D.events.length ? "<table>" + D.events.slice(0, 15).map(function (e) { return "<tr><td class=small>" + esc(e.at) + "</td><td>" + esc(e.entity) + "</td><td class=small>" + esc(e.note || e.kind) + "</td><td class=small>" + esc(e.who) + "</td></tr>"; }).join("") + "</table>" : "<div class=small>還沒有變更</div>") + "</div>";
    return h;
  }

  var RENDER = { main: pgMain, timeline: pgTimeline, dag: pgDag, sdd: pgSdd, spec: pgSpec, arch: pgArch, dreaming: pgDream, handoff: pgHandoff, report: pgReport };
  function route() { var r = (location.hash || "").replace(/^#\/?/, ""); return RENDER[r] ? r : "main"; }
  function counts() { return { main: D.tasks.filter(function (t) { return t.approval === "pending"; }).length, dreaming: D.dream.pending_reviews, arch: D.arch.infra_updates.filter(function (u) { return u.status === "pending"; }).length, report: D.report.kpi.risks }; }

  function draw() {
    var r = route(), c = counts(), keep = $page.parentNode.scrollTop;
    $nav.innerHTML = '<h1>' + esc(D.project) + '</h1><div class=sub>' + esc(D.db_name) + " · rev " + D.rev + "</div>" + PAGES.map(function (p) { return '<a href="#' + p[0] + '" class="' + (p[0] === r ? "on" : "") + '">' + p[1] + (c[p[0]] ? '<span class=badge>' + c[p[0]] + "</span>" : "") + "</a>"; }).join("");
    var cur = PAGES.filter(function (p) { return p[0] === r; })[0][1];
    $page.innerHTML = '<div class=top><h2>' + cur + '</h2>' + (D.sample ? chip("範例資料", "warn") : "") + chip("今天 " + D.today) + chip("快照 " + D.generated_at) + '<span class=sp></span></div>' + RENDER[r]();
    $page.parentNode.scrollTop = keep;
    var n = B.count(), fab = document.getElementById("fab");
    fab.textContent = "指令籃 " + (n ? "· " + n : ""); fab.className = "fab " + (n ? "pri" : ""); drawDrawer();
  }

  function drawDrawer() {
    var el = document.getElementById("drawer"); if (!S.drawer) { el.style.display = "none"; return; }
    el.style.display = "flex";
    var ops = B.ops(), txt = ops.length ? B.prompt() : "";
    el.innerHTML = '<header><b>指令籃</b>' + chip(ops.length + " 個操作") + '<span class=sp></span><button class="ghost" ' + A("drawer") + ">✕</button></header><div class=body>" +
      (B.swept ? "<div class='chip ok'>偵測到上一批已套用，籃子已清空</div>" : "") +
      (ops.length ? ops.map(function (o, i) { return '<div class=item><div style="flex:1"><span class=mono>' + esc(o.op) + '</span><div class=small>' + esc(o._label || "") + '</div></div><button class="sm ghost" ' + A("rmop", i) + ">✕</button></div>"; }).join("") : "<div class=empty>空的。在畫面上做修改，操作會先放在這裡。</div>") +
      (ops.length ? '<label class=f>備註</label><input id=bnote value="' + esc(B.state.note) + '" style="width:100%"><label class=f>衝突時（資料庫已被改過）</label><select id=bconf><option value="skip"' + (B.state.on_conflict === "skip" ? " selected" : "") + ">跳過該項並回報（建議）</option><option value=warn" + (B.state.on_conflict === "warn" ? " selected" : "") + ">仍套用並警告</option><option value=abort" + (B.state.on_conflict === "abort" ? " selected" : "") + ">整批中止</option></select><label class=f>貼給 Cowork 的內容（也可手動全選複製）</label><textarea id=bout readonly style='min-height:150px' class=mono>" + esc(txt) + "</textarea>" : "") + "</div>" +
      (ops.length ? "<footer class=row><button class=pri " + A("copyprompt") + ">複製給 Cowork</button><button " + A("copyjson") + ">只複製 JSON</button><span class=sp></span><button " + A("clearb") + ">清空</button></footer>" : "") +
      '<div class="small mute" style="padding:0 14px 10px">畫面是唯讀快照（rev ' + D.rev + "）。套用後請 Claude 重建畫面。</div>";
    var ta = el.querySelector("#bout"); if (ta) ta.addEventListener("focus", function () { ta.select(); });
  }

  // ---------- 事件 ----------
  var ACT = {
    task: function (p) { taskModal(p); }, newtask: newTaskModal, drawer: function () { S.drawer = !S.drawer; },
    op: function (p) { add(p[0], p[1]); },
    dagsel: function (p) { S.dagSel = S.dagSel === p ? null : p; }, archsel: function (p) { S.archSel = p; }, scn: function (p) { S.handScn = p; },
    hchk: function (p, el) { var L = S.handChecked.ids, i = L.indexOf(p); if (el.checked && i < 0) L.push(p); if (!el.checked && i >= 0) L.splice(i, 1); },
    rmop: function (p) { B.removeAt(p); },
    clearb: function () { B.clear(); },
    unlink: function (p) { add({ op: "feature.unlink", src: p[0], dst: p[1] }, "移除依賴 " + p[0] + " → " + p[1]); },
    link: function (p) { form("新增上游依賴 → " + p, [{ k: "src", label: "上游需求", type: "select", options: D.dag.features.filter(function (f) { return f.id !== p && f.up.indexOf(f.id) < 0; }).map(function (f) { return { v: f.id, l: f.id + " " + f.title }; }) }], function (v) { add({ op: "feature.link", src: v.src, dst: p }, "新增依賴 " + v.src + " → " + p); }); },
    featstatus: function (p) { var f = byId(D.dag.features, p); form(p + " 狀態", [{ k: "status", label: "狀態", type: "select", options: ["todo", "draft", "doing", "review", "done"], value: f.status }], function (v) { if (v.status === f.status) return; add({ op: "feature.set", id: p, status: v.status, expect: { status: f.status } }, p + " 狀態 " + f.status + " → " + v.status); }); },
    featrm: function (p) { add({ op: "feature.remove", id: p }, "刪除需求 " + p); },
    addfeat: function () { form("新增需求", [{ k: "title", label: "標題" }, { k: "summary", label: "說明", type: "textarea" }, { k: "parents", label: "上游（逗號分隔，可留空）", ph: "F1-3" }], function (v) { if (!v.title) { toast("請填標題"); return false; } var o = { op: "feature.add", title: v.title }; if (v.summary) o.summary = v.summary; var ps = v.parents.split(/[,，\s]+/).filter(Boolean); if (ps.length) o.parents = ps; add(o, "新增需求 " + v.title); }); },
    dagcommit: function () { form("dag commit", [{ k: "title", label: "commit 說明" }], function (v) { if (!v.title) return false; add({ op: "dag.commit", title: v.title }, "DAG commit：" + v.title); }); },
    dagtag: function () { form("打 tag", [{ k: "name", label: "tag 名稱", ph: "v0.4" }], function (v) { if (!v.name) return false; add({ op: "dag.tag", name: v.name }, "標記 " + v.name); }); },
    dagrestore: function () { form("還原版本（會產生新的 commit）", [{ k: "to", label: "還原到", type: "select", options: D.dag.commits.map(function (c) { return { v: c.tag || c.id, l: (c.tag ? c.tag + " · " : "") + c.id + " " + c.title }; }) }], function (v) { add({ op: "dag.restore", to: v.to }, "還原到 " + v.to); }); },
    sddstart: function (p) { add({ op: "sdd.start", feature: p }, "開始 " + p + " 的 SDD 訪談"); },
    sddstage: function (p) { add({ op: "sdd.stage", session: p[0], stage: p[1] }, "階段 → " + p[1]); },
    answer: function (p) { var opts = p[3]; form("回答 Q" + p[1], [opts.length ? { k: "a", label: p[2], type: "select", options: opts.concat(["（自己寫）"]) } : { k: "a", label: p[2], type: "textarea" }, { k: "t", label: "補充 / 自訂答案", type: "textarea" }], function (v) { var a = (v.t || (v.a !== "（自己寫）" ? v.a : "")).trim(); if (!a) { toast("請填答案"); return false; } add({ op: "sdd.answer", session: p[0], seq: p[1], answer: a }, "Q" + p[1] + " → " + a); }); },
    skipq: function (p) { add({ op: "sdd.skip", session: p[0], seq: p[1] }, "略過 Q" + p[1]); },
    askq: function (p) { form("新問題", [{ k: "q", label: "問題", type: "textarea" }], function (v) { if (!v.q) return false; add({ op: "sdd.ask", session: p, question: v.q }, "新問題：" + v.q); }); },
    prop: function (p) { add({ op: "sdd.proposal", session: p[0], temp_id: p[1], decision: p[2] }, (p[2] === "accept" ? "採用 " : "不要 ") + p[1]); },
    sddfinish: function (p) { add({ op: "sdd.finish", session: p }, "結束訪談 " + p); },
    expandall: function () { var ed = D.expand_draft; ed.steps.forEach(function (s) { var o = { op: "task.add", title: s.title, stage: s.stage, spec_id: ed.spec, note: "預估 " + s.workdays + " 工作天" }; if (ed.parent_task) o.parent_id = ed.parent_task; B.addOp(o, "新增任務：" + s.title); }); toast("已加入 " + ed.steps.length + " 個任務"); },
    infrasync: function () { form("同步基礎設施目錄", [{ k: "file", label: "目錄檔路徑", value: "arch/reference/infra-catalog-next.json" }], function (v) { add({ op: "infra.sync", file: v.file }, "同步 " + v.file); }); },
    asset: function (p, el) { add({ op: "asset.set", id: p[0], mounted: el.checked ? 1 : 0, expect: { mounted: p[1] } }, (el.checked ? "掛載 " : "卸載 ") + p[2]); },
    approve: function (p) { if (!p[1]) return add({ op: "review.approve", id: p[0] }, "核准 " + p[2]); form("核准（有衝突）", [{ k: "resolution", label: "怎麼處理衝突", type: "select", options: [{ v: "keep_new", l: "用新的" }, { v: "keep_old", l: "保留舊的" }, { v: "merged_manually", l: "我已手動合併" }] }], function (v) { add({ op: "review.approve", id: p[0], resolution: v.resolution }, "核准 " + p[2] + "（" + v.resolution + "）"); }); },
    reject: function (p) { form("退回 " + p[1], [{ k: "reason", label: "原因（可留空）" }], function (v) { var o = { op: "review.reject", id: p[0] }; if (v.reason) o.reason = v.reason; add(o, "退回 " + p[1]); }); },
    hsend: function () { var sc = D.handoff.scenarios[S.handScn], to = document.getElementById("hto").value; add({ op: "handoff.commit", to: to, scenario: S.handScn, task_id: sc.task_id, feature: sc.feature, items: S.handChecked.ids.slice(), message: document.getElementById("hmsg").value || sc.title, stack: document.getElementById("hstack").checked }, "交接給 " + to + "：" + sc.label); },
    copyprompt: function () { doCopy(B.prompt()); }, copyjson: function () { doCopy(B.json()); }
  };
  function doCopy(t) { B.copy(t, function (ok) { if (ok) toast("已複製"); else { toast("無法自動複製，請在下方文字框全選複製"); var ta = document.getElementById("bout"); if (ta) { ta.value = t; ta.focus(); ta.select(); } } }); }

  document.addEventListener("click", function (e) {
    var el = e.target; while (el && el !== document && !(el.getAttribute && el.getAttribute("data-act"))) el = el.parentNode;
    if (!el || el === document || el.tagName === "INPUT" && el.type === "checkbox") return;
    run(el);
  });
  document.addEventListener("change", function (e) {
    var el = e.target;
    if (el.id === "bnote") { B.setNote(el.value); return; }
    if (el.id === "bconf") { B.setConflict(el.value); return; }
    if (el.tagName === "INPUT" && el.type === "checkbox" && el.getAttribute("data-act")) run(el);
  });
  function run(el) {
    var f = ACT[el.getAttribute("data-act")], p = el.getAttribute("data-p"); if (!f) return;
    f(p ? JSON.parse(p) : undefined, el); if (!$over.querySelector(".modal")) draw();
  }
  B.on(function () { if (!$over.querySelector(".modal")) draw(); });
  window.addEventListener("hashchange", function () { draw(); });
  document.getElementById("fab").addEventListener("click", function () { S.drawer = !S.drawer; draw(); });
  draw();
})();
