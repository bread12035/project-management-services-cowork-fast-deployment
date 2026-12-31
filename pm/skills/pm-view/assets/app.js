/* app.js - the 6-page read-only Project Management view (warm-paper Ivory, three-column shell). Data comes from the embedded #pm-data.
 * Every button that changes data only puts an op into the change basket (basket.js), drag-and-drop on the board included.
 * "How to look" settings (side panels, grouping, filters) are view prefs in localStorage and never produce ops. */
(function () {
  "use strict";
  var ALL = JSON.parse(document.getElementById("pm-data").textContent);
  var PIDS = ALL.order || [];
  var PID = null, offs = [], BASKETS = {};
  try { PID = window.PMBasket.store.get("pm:current"); } catch (e) { /* ignore */ }
  if (PIDS.indexOf(PID) < 0) PID = PIDS[0];
  function on(target, type, fn) { target.addEventListener(type, fn); offs.push(function () { target.removeEventListener(type, fn); }); }
  function switchProject(id) {
    window.PMBasket.store.set("pm:current", id); PID = id;
    offs.forEach(function (f) { f(); }); offs = [];
    document.getElementById("over").innerHTML = "";
    boot();
  }
  function boot() {
  var D = ALL.projects ? ALL.projects[PID] : ALL;
  var CFG = D.config || { layout: { left: "full", right: "open" } };
  // one basket object per project for the life of the page, so a database write still running after a switch ends in the right place
  var BK = D.project_id || D.project, B = BASKETS[BK] || (BASKETS[BK] = new window.PMBasket({ project: BK, id: D.project_id, db_name: D.db_name, rev: D.rev, applied_batches: D.applied_batches }));
  B.listeners = [];
  var ST = window.PMBasket.store, PERSIST = window.PMBasket.persistent;
  var $top = document.getElementById("top"), $left = document.getElementById("left"), $center = document.getElementById("center"), $right = document.getElementById("right");
  var $over = document.getElementById("over"), $drawer = document.getElementById("drawer");
  var F = D.features, AR = D.arch;

  // ---------- small helpers ----------
  var STATUS = { backlog: "Backlog", todo: "To do", doing: "Doing", review: "Review", done: "Done" }, SORDER = ["backlog", "todo", "doing", "review", "done"];
  var STAGES = ["Requirements", "Design", "Build", "Refactor", "Test", "Verify"];
  var STAGE_CHIP = { Requirements: "blue", Design: "amber", Build: "green", Test: "purple", Verify: "gray", Refactor: "pink" };
  var FEAT_STATUS = ["todo", "draft", "doing", "review", "done"], FST_LABEL = { todo: "Not started", draft: "Draft", doing: "Doing", review: "Review", done: "Done" };
  var REQ_STEPS = ["intake", "clarifying", "spec", "review", "done"];
  var REQ_LABEL = { intake: "Intake", clarifying: "Clarify", spec: "Spec & design", review: "Review", done: "Done", abandoned: "Abandoned" };
  var ICON = { req: "M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6", main: "M4 5h4v14H4zM10 5h4v9h-4zM16 5h4v12h-4z", timeline: "M4 6h10M8 12h12M6 18h9",
    features: "M3 10h6v4H3zM15 4h6v4h-6zM15 16h6v4h-6zM9 12h3l3-6M12 12l3 6", arch: "M12 3l9 5-9 5-9-5zM3 13l9 5 9-5", handoff: "M4 8h14l-3-3M20 16H6l3 3", report: "M5 20V10M12 20V4M19 20v-7",
    code: "M8 7l-5 5 5 5M16 7l5 5-5 5M14 4l-4 16", err: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6zM9 12l2 2 4-4", walk: "M4 5h7a3 3 0 0 1 3 3v12a2 2 0 0 0-2-2H4zM20 5h-7", diag: "M10 4a6 6 0 1 0 0 12 6 6 0 0 0 0-12zM15 15l5 5" };
  var PAGES = [["req", "Requirement Clarification"], ["features", "Feature Map"], ["arch", "Architecture"], ["main", "Board"], ["timeline", "Timeline"], ["report", "Report"]];
  var ARROW_L = "M15 6l-6 6 6 6", ARROW_R = "M9 6l6 6-6 6";
  var AW = 148, AH = 64;

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function A(name, p) { return 'data-act="' + name + '"' + (p === undefined ? "" : ' data-p="' + esc(JSON.stringify(p)) + '"'); }
  function chip(t, k) { return '<span class="chip chip-' + (k || "gray") + '">' + esc(t) + "</span>"; }
  function byId(list, id) { for (var i = 0; i < list.length; i++) if (list[i].id === id) return list[i]; return null; }
  function task(id) { return byId(D.tasks, id); }
  function feat(id) { return byId(F.nodes, id); }
  function md(s) { return s ? String(s).slice(5, 10).replace("-", "/") : "-"; }
  function dnum(s) { var p = String(s).slice(0, 10).split("-"); return Math.round(Date.UTC(+p[0], +p[1] - 1, +p[2]) / 864e5); }
  function dstr(n) { var d = new Date(n * 864e5); return (d.getUTCMonth() + 1 < 10 ? "0" : "") + (d.getUTCMonth() + 1) + "/" + (d.getUTCDate() < 10 ? "0" : "") + d.getUTCDate(); }
  function icon(d, sw, cls) { return '<svg class="' + (cls || "ico") + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="' + (sw || 1.8) + '" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' + d + '"/></svg>'; }
  function toast(t) { var e = document.createElement("div"); e.className = "toast"; e.setAttribute("role", "status"); e.textContent = t; document.body.appendChild(e); setTimeout(function () { e.remove(); }, 2400); }
  function add(op, label) { var r = B.addOp(op, label); toast(r === "cancelled" ? "Cancelled the opposite change already in the basket" : r === "merged" ? "Merged into the basket" : "Added to the basket"); }
  function stChip(s) { return chip(STATUS[s] || s, { done: "green", doing: "blue", review: "amber" }[s] || "gray"); }
  function fChip(s) { return chip(FST_LABEL[s] || s, { done: "green", doing: "blue", review: "amber", draft: "amber" }[s] || "gray"); }
  function fstClass(s) { return { done: "st-done", doing: "st-doing", review: "st-review", draft: "st-review" }[s] || "st-todo"; }
  function isPend(id) { return B.ops().some(function (o) { return o.id === id || o.task === id || o.feature === id ; }); }
  function pendMark(id) { return isPend(id) ? ' <span class="chip pendmark">pending</span>' : ""; }
  function bar(p, big) { return '<div class="bar' + (big ? " big" : "") + (p === 100 ? " ok" : "") + '"><i style="width:' + p + '%"></i></div>'; }
  // very small markdown renderer for spec text and reports (headings, bullets, `code`, paragraphs)
  function mdHtml(t) {
    var out = [], inList = false, code = null, tbl = null;
    function inl(s) { return esc(s).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>"); }
    function endList() { if (inList) { out.push("</ul>"); inList = false; } }
    function endTbl() { if (tbl) { out.push('<div class="scrollx"><table>' + tbl.map(function (r, i) { return "<tr>" + r.map(function (c) { return (i ? "<td>" : "<th>") + inl(c) + (i ? "</td>" : "</th>"); }).join("") + "</tr>"; }).join("") + "</table></div>"); tbl = null; } }
    String(t || "").split("\n").forEach(function (ln) {
      var m;
      if (code) { if (/^```/.test(ln)) { out.push('<pre class="fdoc">' + esc(code.join("\n")) + "</pre>"); code = null; } else code.push(ln); return; }
      if (/^```/.test(ln)) { endList(); endTbl(); code = []; return; }
      if (/^\s*\|.*\|\s*$/.test(ln)) { endList(); var cells = ln.trim().replace(/^\||\|$/g, "").split("|").map(function (c) { return c.trim(); }); if (cells.every(function (c) { return /^:?-{2,}:?$/.test(c); })) return; (tbl = tbl || []).push(cells); return; }
      endTbl();
      if ((m = /^(#{1,4})\s+(.*)$/.exec(ln))) { endList(); out.push("<h" + (m[1].length + 2) + ' class="mdh">' + inl(m[2]) + "</h" + (m[1].length + 2) + ">"); }
      else if ((m = /^\s*(?:[-*]|\d+\.)\s+(.*)$/.exec(ln))) { if (!inList) { out.push("<ul>"); inList = true; } out.push("<li>" + inl(m[1]) + "</li>"); }
      else if (!ln.trim()) endList();
      else { endList(); out.push("<p>" + inl(ln) + "</p>"); }
    });
    if (code) out.push('<pre class="fdoc">' + esc(code.join("\n")) + "</pre>");
    endList(); endTbl();
    return '<div class="md">' + out.join("") + "</div>";
  }

  // ---------- prefs (how to look only: never in the db, never an op) ----------
  var KEYP = function (n) { return "pm:" + (D.project_id || D.project) + ":" + n; };
  function load(n, def) { try { var s = ST.get(KEYP(n)); if (s) return JSON.parse(s); } catch (e) { /* ignore */ } return def; }
  function save(n, v) { try { ST.set(KEYP(n), JSON.stringify(v)); } catch (e) { /* ignore */ } }
  var DEF = { page: "req", req: "", left: "full", right: "open", group: "status", stage: "all", owner: "all", showPct: true, showSpec: true,
    tlRange: "all", tlPrereq: true, tlMine: false, fmView: "map", fmStatus: "all", fmHideDone: false, protoSel: "", algo: "", showRem: false, codeHideDone: false };
  var saved = load("prefs", null), P = {}, k0;
  for (k0 in DEF) P[k0] = saved && saved[k0] !== undefined && typeof saved[k0] === typeof DEF[k0] ? saved[k0] : DEF[k0];
  if (!(saved && (saved.left === "full" || saved.left === "rail"))) P.left = (CFG.layout && CFG.layout.left) || "full";
  if (!(saved && (saved.right === "open" || saved.right === "closed"))) P.right = window.innerWidth < 1100 ? "closed" : ((CFG.layout && CFG.layout.right) || "open");   // decided on the first load only
  if (!P.algo) P.algo = (D.config && D.config.completion_method) || "average";
  function setP(k, v) { P[k] = v; save("prefs", P); }
  save("prefs", P);

  // seen: what is new or changed since the last visit
  var CH = {}, seen = load("seen", null);
  (function () { var cur = {}; D.tasks.forEach(function (t) { cur[t.id] = [t.status, t.pct, t.owner, t.start_date, t.end_date, t.approval, t.handoff_state].join("|"); });
    if (seen && seen.tasks) for (var id in cur) if (seen.tasks[id] !== cur[id]) CH[id] = seen.tasks[id] ? "changed" : "new";
    save("seen", { last_seen_rev: D.rev, tasks: cur }); })();
  var NOTES = load("notes", {});

  // ---------- transient state (not saved) ----------
  var firstPend = D.tasks.filter(function (t) { return t.approval === "pending"; })[0] || D.tasks[0] || {};
  var S = { sel: { main: firstPend.id, timeline: firstPend.id, features: (F.roots || [])[0], code: null, walk: "project", diag: null, red: null, redScope: "project", cg: null, dl: null, cp: null }, codeRepo: "", dlRepo: "", dlLog: "", cpRepo: "",
    shift: 3, fsel: 0, scrollTo: 0, archNode: null, diff: null, packProject: "", drawer: false, drag: null };
  function route() { var r = (location.hash || "").replace(/^#\/?/, ""); return PG[r] ? r : (PG[P.page] ? P.page : "req"); }

  // ---------- form modal ----------
  function closeModal() { $over.innerHTML = ""; draw(); }
  function form(title, fields, submit, btn, extra) {
    var h = '<div class="modal-bg"><div class="modal" role="dialog" aria-modal="true" aria-label="' + esc(title) + '"><h2>' + esc(title) + "</h2>" + (extra || "");
    fields.forEach(function (f) {
      h += '<label class="f">' + esc(f.label) + "</label>";
      if (f.type === "select") h += '<select name="' + f.k + '">' + f.options.map(function (o) { var v = o.v !== undefined ? o.v : o, l = o.l !== undefined ? o.l : o; return '<option value="' + esc(v) + '"' + (String(v) === String(f.value) ? " selected" : "") + ">" + esc(l) + "</option>"; }).join("") + "</select>";
      else if (f.type === "textarea") h += '<textarea name="' + f.k + '">' + esc(f.value || "") + "</textarea>";
      else h += '<input name="' + f.k + '" type="' + (f.type || "text") + '" value="' + esc(f.value == null ? "" : f.value) + '"' + (f.ph ? ' placeholder="' + esc(f.ph) + '"' : "") + ' style="width:100%">';
    });
    h += '<div class="row" style="margin-top:12px"><span class="sp"></span><button class="btn" data-m="cancel">Cancel</button><button class="btn pri" data-m="ok">' + esc(btn || "Add to basket") + "</button></div></div></div>";
    $over.innerHTML = h;
    var root = $over.firstChild, first = root.querySelector("input,select,textarea"); if (first) first.focus();
    root.addEventListener("click", function (e) {
      var m = e.target.getAttribute && e.target.getAttribute("data-m");
      if (e.target === root || m === "cancel") return closeModal();
      if (m === "ok") { var v = {}; fields.forEach(function (f) { var el = root.querySelector('[name="' + f.k + '"]'); v[f.k] = el ? el.value : ""; }); if (submit(v) !== false) closeModal(); }
    });
    root.addEventListener("keydown", function (e) { if (e.key === "Escape") closeModal(); });
  }
  function csv(s) { return String(s || "").split(/[,\s]+/).filter(Boolean); }

  // ---------- tasks: pending overlay, field setter, modals ----------
  function eff(t) {                                               // the task as it will look once the basket is applied
    var o = null; B.ops().forEach(function (x) { if (x.op === "task.set" && x.id === t.id) o = x; });
    if (!o) return t;
    var c = Object.assign({}, t); for (var k in o) if (k !== "op" && k !== "id" && k !== "expect" && k.charAt(0) !== "_") c[k] = o[k];
    if (o.status === "done" && o.pct === undefined) c.pct = 100;
    c._pend = true; return c;
  }
  function setTaskField(id, field, value, label) {                 // one field of a task: merges into the basket, and going back to the saved value removes it
    var t = task(id), L = B.ops(), op = null, i;
    for (i = 0; i < L.length; i++) if (L[i].op === "task.set" && L[i].id === id) { op = L[i]; break; }
    if (String(value == null ? "" : value) === String(t[field] == null ? "" : t[field])) {
      if (op && field in op) {
        var back = { op: "task.set", id: id, expect: {} }; back[field] = t[field]; back.expect[field] = t[field];
        B.addOp(back, op._label); toast("Back to the saved value; removed from the basket");
      }
      return;
    }
    var o = { op: "task.set", id: id, expect: {} }; o[field] = value; o.expect[field] = t[field]; add(o, label);
  }
  function taskModal(id) {
    var o = task(id), deps = o.deps || [], others = D.tasks.filter(function (x) { return x.id !== id; });
    function fld(k, label, type, val, opts) {
      var c = '<div class="fld"><label for="f_' + k + '">' + label + "</label>";
      if (type === "select") c += '<select id="f_' + k + '" name="' + k + '">' + opts.map(function (x) { var v = x.v || x, l = x.l || x; return '<option value="' + v + '"' + (v === val ? " selected" : "") + ">" + l + "</option>"; }).join("") + "</select>";
      else c += '<input id="f_' + k + '" name="' + k + '" type="' + type + '" value="' + esc(val) + '">';
      return c + "</div>";
    }
    var h = '<div class="modal-bg"><div class="modal" role="dialog" aria-modal="true" aria-label="Edit ' + id + '"><div class="row"><h2>' + esc(id) + " " + esc(o.title) + '</h2><span class="sp"></span><button class="btn sm" data-m="cancel" aria-label="Close">✕</button></div>' +
      '<div class="small mute">Changes go into the basket only; the project changes after Claude applies it.</div>' +
      '<div class="row sm13">Prerequisites: ' + (deps.length ? deps.map(function (d) { return chip(d) + '<button class="btn sm" data-rm="' + d + '" aria-label="Remove prerequisite ' + d + '">✕</button>'; }).join(" ") : "none") + "</div>" +
      '<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px 12px">' +
      fld("status", "Status", "select", o.status, SORDER.map(function (k) { return { v: k, l: STATUS[k] }; })) + fld("pct", "Progress %", "number", o.pct) +
      fld("stage", "Stage", "select", o.stage, STAGES) + fld("owner", "Owner", "text", o.owner || "") +
      fld("start_date", "Start", "date", o.start_date || "") + fld("end_date", "End", "date", o.end_date || "") +
      fld("approval", "Approval", "select", o.approval, ["none", "pending", "approved"]) + fld("title", "Title", "text", o.title) + "</div>" +
      '<div class="row" style="margin-top:8px"><button class="btn pri" data-m="save">Save changes</button><label class="sr-only" for="f_dep">Add prerequisite</label><select id="f_dep" data-sel="dep"><option value="">+ Prerequisite…</option>' + others.map(function (x) { return '<option value="' + x.id + '">' + x.id + " " + esc(x.title) + "</option>"; }).join("") + "</select></div>" +
      '<div class="row">Push back <input data-days aria-label="Working days" type="number" value="1" style="width:72px"> working days <button class="btn sm" data-m="shift">Push back (moves followers)</button><button class="btn sm" data-m="early">Pull forward</button><span class="sp"></span>' +
      '<button class="btn sm" data-m="remove">Delete</button></div></div></div>';
    $over.innerHTML = h;
    var root = $over.firstChild;
    root.addEventListener("change", function (e) { if (e.target.getAttribute("data-sel") === "dep" && e.target.value) { add({ op: "dep.add", task: id, after: e.target.value }, id + " prerequisite + " + e.target.value); closeModal(); } });
    root.addEventListener("keydown", function (e) { if (e.key === "Escape") closeModal(); });
    root.addEventListener("click", function (e) {
      var m = e.target.getAttribute && e.target.getAttribute("data-m"), rm = e.target.getAttribute && e.target.getAttribute("data-rm");
      if (e.target === root || m === "cancel") return closeModal();
      if (rm) { add({ op: "dep.remove", task: id, after: rm }, id + " prerequisite - " + rm); return closeModal(); }
      var days = parseInt(root.querySelector("[data-days]").value, 10) || 0;
      if (m === "shift" || m === "early") { add({ op: "task.shift", id: id, days: m === "shift" ? days : -days }, id + (m === "shift" ? " pushed back " : " pulled forward ") + days + " working days"); return closeModal(); }
      if (m === "remove") { add({ op: "task.remove", id: id, confirm: true }, "Delete " + id); return closeModal(); }
      if (m === "save") {
        var op = { op: "task.set", id: id, expect: {} }, n = 0, parts = [];
        ["status", "pct", "stage", "owner", "start_date", "end_date", "approval", "title"].forEach(function (k) {
          var el = root.querySelector('[name="' + k + '"]'), v = el.value; if (k === "pct") v = parseInt(v, 10) || 0; if (v === "" && /date|owner/.test(k)) v = null;
          if (String(v == null ? "" : v) !== String(o[k] == null ? "" : o[k])) { op[k] = v; op.expect[k] = o[k]; n++; parts.push(k + "=" + v); }
        });
        if (!n) { closeModal(); return toast("No changes"); }
        add(op, id + ": " + parts.join(", ")); closeModal();
      }
    });
    var f0 = root.querySelector("select,input"); if (f0) f0.focus();
  }
  function newTaskModal() {
    form("New task", [{ k: "title", label: "Title" }, { k: "stage", label: "Stage", type: "select", options: STAGES, value: "Build" }, { k: "owner", label: "Owner" }, { k: "start_date", label: "Start", type: "date" }, { k: "end_date", label: "End", type: "date" }, { k: "after", label: "Prerequisite tasks (comma separated, optional)", ph: "T-105,T-106" }], function (v) {
      if (!v.title) { toast("Please enter a title"); return false; }
      var o = { op: "task.add", title: v.title, stage: v.stage }; if (v.owner) o.owner = v.owner; if (v.start_date) o.start_date = v.start_date; if (v.end_date) o.end_date = v.end_date;
      var af = csv(v.after); if (af.length) o.after = af;
      add(o, "New task " + v.title);
    });
  }

  // ---------- left-panel controls ----------
  function selectCtl(label, act, val, opts) { return '<label class="fld">' + esc(label) + '<select ' + A(act) + ">" + opts.map(function (o) { return '<option value="' + esc(o[0]) + '"' + (String(o[0]) === String(val) ? " selected" : "") + ">" + esc(o[1]) + "</option>"; }).join("") + "</select></label>"; }
  function segCtl(label, act, val, opts) { return '<div class="fld" role="group" aria-label="' + esc(label) + '">' + esc(label) + '<div class="seg">' + opts.map(function (o) { return '<button class="btn' + (String(o[0]) === String(val) ? " on" : "") + '" aria-pressed="' + (String(o[0]) === String(val)) + '" ' + A(act, o[0]) + ">" + esc(o[1]) + "</button>"; }).join("") + "</div></div>"; }
  function switchCtl(label, act, on, sub, p) { return '<button class="switch" role="switch" aria-checked="' + !!on + '" ' + A(act, p) + "><span>" + esc(label) + (sub ? "<small>" + esc(sub) + "</small>" : "") + '</span><span class="tg"></span></button>'; }
  function setH(t) { return '<div class="set-h" style="margin:0">' + esc(t) + "</div>"; }

  // ---------- shared: task detail (right panel) ----------
  function waitDays(t) { return t.approval_at ? Math.max(0, dnum(D.today) - dnum(t.approval_at)) : 0; }
  function tags(t, big) {
    return (t.approval === "pending" ? '<div class="' + (big ? "warnbar" : "tag w") + '">Waiting for your approval · ' + waitDays(t) + " days</div>" : "") +
      (t.handoff_state === "pending" ? '<div class="' + (big ? "infobar" : "tag i") + '">Handed to "' + esc(t.handoff_to) + '" · awaiting confirmation</div>' : "");
  }
  function noteBox(id) { return '<label class="fld">Private note (stays in this browser, never sent to Claude)<textarea data-note="' + esc(id) + '" aria-label="Private note for ' + esc(id) + '">' + esc(NOTES[id] || "") + "</textarea></label>"; }
  function featsOfTask(id) { return F.nodes.filter(function (f) { return f.own_tasks.indexOf(id) >= 0; }); }

  // ---------- page: Board (drag and drop) ----------
  function boardTasks() {
    return D.tasks.map(eff).filter(function (t) { return (P.stage === "all" || t.stage === P.stage) && (P.owner === "all" || (P.owner === "you" ? /you/i.test(t.owner || "") : /claude/i.test(t.owner || ""))); });
  }
  function boardCols() {
    return P.group === "stage" ? STAGES.map(function (s) { return { k: s, field: "stage", name: s, dot: "dotc-" + STAGE_CHIP[s], f: function (t) { return t.stage === s; } }; }) :
      SORDER.map(function (s) { return { k: s, field: "status", name: STATUS[s], dot: "dot-" + s, f: function (t) { return t.status === s; } }; });
  }
  var BOARD = {
    head: function () { var n = boardTasks().length; return { title: "Task board", sub: "Drag a card to another column to change its " + (P.group === "stage" ? "stage" : "status") + ". The project changes only after Claude applies the basket. Click a card for details.", act: '<span class="small mute">' + n + " cards · grouped by " + (P.group === "stage" ? "stage" : "status") + '</span><button class="btn pri" ' + A("newtask") + ">+ New task</button>" }; },
    left: function () { return selectCtl("Stage", "setStage", P.stage, [["all", "All"]].concat(STAGES.map(function (s) { return [s, s]; }))) + selectCtl("Owner", "setOwner", P.owner, [["all", "All"], ["you", "You"], ["claude", "Claude"]]) +
      segCtl("Group by", "setGroup", P.group, [["status", "Status"], ["stage", "Stage"]]) + switchCtl("Show progress bars", "togPct", P.showPct) + switchCtl("Show spec names", "togSpec", P.showSpec); },
    center: function () {
      var L = boardTasks(), cols = boardCols();
      return '<div class="board">' + cols.map(function (c) {
        var cards = L.filter(c.f);
        return '<section class="bcol" data-col="' + esc(c.k) + '" aria-label="' + esc(c.name) + '"><div class="ch"><span class="dot ' + c.dot + '"></span>' + esc(c.name) + '<span class="n">' + cards.length + "</span></div>" +
          (cards.map(function (t) {
            return '<div class="kcard" draggable="true" role="button" tabindex="0" data-card="' + t.id + '" aria-pressed="' + (S.sel.main === t.id) + '" ' + A("selTask", ["main", t.id]) + '><div class="row"><span class="id' + (CH[t.id] ? " newdot" : "") + '">' + t.id + "</span>" + chip(t.stage, STAGE_CHIP[t.stage]) + (CH[t.id] ? '<span class="small mute">' + CH[t.id] + "</span>" : "") + (t._pend ? ' <span class="chip pendmark">moved · pending</span>' : pendMark(t.id)) + "</div>" +
              '<div class="t">' + esc(t.title) + "</div>" + (P.showSpec && t.spec_id ? '<div class="id">spec · ' + esc(t.spec_id) + "</div>" : "") + tags(t) +
              (P.showPct ? '<div class="pg">' + bar(t.pct) + t.pct + "%</div>" : "") +
              '<div class="ft"><b>' + esc(t.owner || "Unassigned") + "</b><span>" + md(t.end_date) + "</span></div></div>";
          }).join("") || '<div class="small mute dropnote">' + (L.length ? "Drop a card here" : "No matching cards") + "</div>") + "</section>";
      }).join("") + "</div>" + '<p class="hint">Drag and drop only adds a change to the basket (the card shows a "pending" mark). Dragging a card back to its saved column removes the change. On a touch screen use the Move to menu in the details panel.</p>';
    },
    right: function () { var t = task(S.sel.main) || D.tasks[0]; return t ? taskPane(eff(t), "board") : '<div class="small mute">No tasks</div>'; }
  };
  function moveOptions(field) { return field === "stage" ? STAGES.map(function (s) { return [s, s]; }) : SORDER.map(function (s) { return [s, STATUS[s]]; }); }
  function taskPane(t, mode) {
    var db = task(t.id), h = '<div class="rt-h">' + (mode === "board" ? "Selected task" : "Selected row") + '</div><div class="row"><span class="mono small mute">' + t.id + "</span>" + chip(t.stage, STAGE_CHIP[t.stage]) + pendMark(t.id) + "</div>" +
      '<h2 class="serif" style="font-size:18px;line-height:1.4">' + esc(t.title) + "</h2>" + tags(t, true);
    var fs = featsOfTask(t.id);
    if (mode === "board") {
      var field = P.group === "stage" ? "stage" : "status";
      h += '<div class="kv"><div>Status</div><div>' + stChip(t.status) + "</div><div>Owner</div><div>" + esc(t.owner || "-") + "</div><div>Due</div><div>" + md(t.end_date) + "</div><div>Progress</div><div>" + t.pct + "%</div><div>Spec</div><div class=\"mono\">" + esc(t.spec_id || "-") + "</div><div>Features</div><div>" + (fs.map(function (f) { return '<a href="#features" ' + A("selFeat", f.id) + ">" + esc(f.id) + "</a>"; }).join(", ") || "-") + "</div></div>";
      h += '<label class="fld">Move to (same as dragging)<select ' + A("moveTask", [t.id, field]) + ">" + moveOptions(field).map(function (o) { return '<option value="' + esc(o[0]) + '"' + (t[field] === o[0] ? " selected" : "") + ">" + esc(o[1]) + "</option>"; }).join("") + "</select></label>";
      h += '<div class="row">' + (t.approval === "pending" ? '<button class="btn pri" ' + A("approve", t.id) + ">Approve</button>" : "") + "</div>";
    } else {
      var deps = (t.deps || []).join(", ") || "-";
      h += '<div class="kv"><div>Owner</div><div>' + esc(t.owner || "-") + "</div><div>Needs</div><div>" + esc(deps) + "</div><div>Start</div><div>" + md(t.start_date) + "</div><div>End</div><div>" + md(t.end_date) + "</div><div>Working days</div><div>" + t.workdays + "</div><div>Done</div><div>" + t.pct + "%</div></div>";
      var so = { op: "task.shift", id: t.id, days: S.shift, expect: { end_date: db.end_date } };
      h += '<div class="rt-h">Push back</div>' + segCtl("Days", "setShift", S.shift, [[-1, "-1 day"], [1, "+1 day"], [3, "+3 days"]]) +
        '<div class="row"><button class="btn pri" ' + A("addop", [so, t.id + (S.shift > 0 ? " pushed back " : " pulled forward ") + Math.abs(S.shift) + " working days"]) + '>Add to basket</button></div>';
    }
    return h + '<div class="row"><button class="btn sm" ' + A("taskedit", t.id) + ">Edit fields…</button></div>" + noteBox(t.id);
  }

  // ---------- page: Timeline ----------
  function tlWindow() {
    var T = D.tasks.filter(function (t) { return t.start_date && t.end_date; }), today = dnum(D.today), a, b, d;
    if (P.tlRange === "week") { d = new Date(today * 864e5).getUTCDay(); a = today - ((d + 6) % 7); b = a + 6; }
    else if (P.tlRange === "month") { var x = new Date(today * 864e5); a = Math.round(Date.UTC(x.getUTCFullYear(), x.getUTCMonth(), 1) / 864e5); b = Math.round(Date.UTC(x.getUTCFullYear(), x.getUTCMonth() + 1, 0) / 864e5); }
    else { a = Math.min.apply(null, T.map(function (t) { return dnum(t.start_date); }).concat([today])) - 1; b = Math.max.apply(null, T.map(function (t) { return dnum(t.end_date); }).concat([today])); }
    return { a: a, b: b, n: b - a + 1, today: today, T: T };
  }
  var TIMELINE = {
    head: function () { return { title: "Timeline: table plus Gantt", sub: "The table on the left lists the tasks; each row has a time bar on the right, and the staircase is the waterfall. The blue line is today.", act: '<span class="legend"><span><i style="background:var(--accent)"></i>Done part</span><span><i style="background:var(--ring)"></i>Not done yet</span><span><i class="lg-done"></i>Finished task</span></span><button class="btn pri" ' + A("newtask") + ">+ New task</button>" }; },
    left: function () { return selectCtl("Time range", "setRange", P.tlRange, [["all", "All"], ["week", "This week"], ["month", "This month"]]) + switchCtl("Highlight prerequisites", "togPrereq", P.tlPrereq) + switchCtl("Only mine", "togMine", P.tlMine); },
    center: function () {
      var w = tlWindow(), N = w.n, sel = task(S.sel.timeline), pre = P.tlPrereq && sel ? (sel.deps || []) : [];
      function pc(day) { return (day - w.a) / N * 100; }
      var rows = w.T.filter(function (t) { return (!P.tlMine || /you/i.test(t.owner || "")) && dnum(t.end_date) >= w.a && dnum(t.start_date) <= w.b; });
      var ticks = "";
      for (var d = w.a; d <= w.b; d += 7) if (Math.abs(d - w.today) > 3) ticks += '<span style="left:' + (pc(d) + 0.5).toFixed(2) + '%">' + dstr(d) + "</span>";
      if (w.today >= w.a && w.today <= w.b) ticks += '<span class="tdy" style="left:' + (pc(w.today) - 0.8).toFixed(2) + '%">' + dstr(w.today) + " today</span>";
      var grid = "repeating-linear-gradient(90deg, var(--border) 0, var(--border) 1px, transparent 1px, transparent " + (7 / N * 100).toFixed(4) + "%)";
      var h = '<div class="scrollx"><div class="tl" role="table" aria-label="Task timeline"><div class="trow th" role="row"><div>ID</div><div>Task</div><div>Stage</div><div>Owner</div><div>Needs</div><div>Start</div><div>End</div><div>Days</div><div>Done</div><div class="gcell"><div class="gscale">' + ticks + "</div></div></div>";
      h += rows.map(function (t) {
        var s = Math.max(w.a, dnum(t.start_date)), e = Math.min(w.b, dnum(t.end_date)), done = t.pct === 100;
        return '<div class="trow" role="row" aria-selected="' + (S.sel.timeline === t.id) + '" data-row="' + t.id + '"><div class="mono">' + t.id + (CH[t.id] ? '<span class="newdot"></span>' : "") + '</div><div><button class="rowbtn" aria-pressed="' + (S.sel.timeline === t.id) + '" ' + A("selTask", ["timeline", t.id]) + ">" + esc(t.title) + "</button></div><div>" + chip(t.stage, STAGE_CHIP[t.stage]) + "</div><div>" + esc(t.owner || "-") + "</div><div>" + esc((t.deps || []).join(", ") || "-") + "</div><div>" + md(t.start_date) + "</div><div>" + md(t.end_date) + "</div><div>" + t.workdays + "</div><div>" + t.pct + "%</div>" +
          '<div class="gcell" style="background:' + grid + '">' + '<div class="gb' + (done ? " done" : "") + (pre.indexOf(t.id) >= 0 ? " pre" : "") + '" style="left:' + pc(s).toFixed(3) + "%;width:" + ((e - s + 1) / N * 100).toFixed(3) + '%"><i style="width:' + t.pct + '%"></i></div>' +
          (w.today >= w.a && w.today <= w.b ? '<div class="today" style="left:' + pc(w.today).toFixed(3) + '%"></div>' : "") + "</div></div>";
      }).join("") + "</div></div>";
      return h + '<p class="hint">The table comes from the start date, end date and prerequisite fields in the database; the bars are computed, never drawn by hand. Click a row to see its details on the right.</p>';
    },
    right: function () { var t = task(S.sel.timeline) || D.tasks[0]; return t ? taskPane(eff(t), "timeline") : ""; }
  };

  // ---------- page: Feature Map (feature first) ----------
  function featVisible(f) {
    if (!(P.fmStatus === "all" || f.status === P.fmStatus) || (P.fmHideDone && f.status === "done")) {
      return f.children.some(function (c) { return featVisible(feat(c)); });
    }
    return true;
  }
  function fcard(f) {
    var need = f.deps.length ? '<div class="fneeds">needs ' + f.deps.map(function (d) { return esc(d); }).join(", ") + "</div>" : "";
    return '<button class="fcard ' + fstClass(f.status) + '" aria-pressed="' + (S.sel.features === f.id) + '" ' + A("selFeat", f.id) + '><div class="row"><span class="mono small">' + esc(f.id) + "</span><b>" + esc(f.title) + "</b>" + fChip(f.status) + (f.blocked_by.length ? chip("blocked", "pink") : "") + (CH[f.id] ? chip("new", "terra") : "") + pendMark(f.id) + "</div>" +
      (f.summary ? '<div class="small mute fsum">' + esc(f.summary) + "</div>" : "") +
      '<div class="pg">' + bar(f.progress) + f.progress + "% · " + f.n_done + "/" + f.n_tasks + " tasks</div>" + need + "</button>";
  }
  function fnode(id) {
    var f = feat(id); if (!f || !featVisible(f)) return "";
    return '<div class="fm-node"><div class="fm-self">' + fcard(f) + "</div>" + (f.children.length ? '<div class="fm-kids">' + f.children.map(fnode).join("") + "</div>" : "") + "</div>";
  }
  // ---------- Prototype & Workflow (top of the Feature Map page): front end = clickable multi-page prototype, back end = business-process flowchart ----------
  var PROTO_KIND = { frontend: "Prototype", backend: "Workflow" };
  function protoKey(p) { return p.scope + ":" + p.kind; }
  function protoCurrent() {
    var items = (typeof CD !== "undefined" && CD.proto) || []; if (!items.length) return null;
    var hit = items.filter(function (p) { return protoKey(p) === P.protoSel; })[0]; if (hit) return hit;
    return items.filter(function (p) { return p.scope === S.sel.features; })[0] || items.filter(function (p) { return p.scope === "project"; })[0] || items[0];
  }
  function wrapLabel(t, n) {
    var words = String(t).split(/\s+/), lines = [""], i;
    for (i = 0; i < words.length; i++) { var l = lines[lines.length - 1]; if (l && (l + " " + words[i]).length > n) lines.push(words[i]); else lines[lines.length - 1] = l ? l + " " + words[i] : words[i]; }
    if (lines.length > 2) { lines = lines.slice(0, 2); lines[1] = lines[1].slice(0, n - 1) + "…"; }
    return lines.map(function (x) { return x.length > n ? x.slice(0, n - 1) + "…" : x; });
  }
  function wfSvg(wf) {
    var LM = 120, CW = 176, LH = 104, NW = 140, NH = 50, by = {}, out = {}, indeg = {}, lane = {}, col = {}, taken = {}, order = [], q = [], i;
    wf.lanes.forEach(function (l, k) { lane[l.id] = k; });
    var edges = wf.edges.map(function (e) { return { from: e.from, to: e.to, label: e.label || "", back: false }; });
    wf.steps.forEach(function (s) { by[s.id] = s; out[s.id] = []; indeg[s.id] = 0; });
    edges.forEach(function (e) { out[e.from].push(e); });
    var state = {};
    function dfs(id) { state[id] = 1; out[id].forEach(function (e) { if (state[e.to] === 1) e.back = true; else if (!state[e.to]) dfs(e.to); }); state[id] = 2; }
    wf.steps.filter(function (s) { return s.type === "start"; }).forEach(function (s) { if (!state[s.id]) dfs(s.id); });
    edges.forEach(function (e) { if (!e.back) indeg[e.to]++; });
    wf.steps.forEach(function (s) { col[s.id] = 0; if (!indeg[s.id]) q.push(s.id); });
    while (q.length) {
      var id = q.shift(); order.push(id);
      while (taken[lane[by[id].lane] + ":" + col[id]]) col[id]++;
      taken[lane[by[id].lane] + ":" + col[id]] = 1;
      out[id].forEach(function (e) { if (e.back) return; col[e.to] = Math.max(col[e.to], col[id] + 1); if (--indeg[e.to] === 0) q.push(e.to); });
    }
    var maxc = 0; order.forEach(function (k) { maxc = Math.max(maxc, col[k]); });
    function cx(id) { return LM + col[id] * CW + NW / 2; }
    function cy(id) { return lane[by[id].lane] * LH + LH / 2; }
    var W = LM + (maxc + 1) * CW, H = wf.lanes.length * LH + 36, g = "", n = 0;
    wf.lanes.forEach(function (l, k) {
      g += '<rect class="wf-lane wf-lane' + (k % 2) + '" x="0" y="' + k * LH + '" width="' + W + '" height="' + LH + '"/><text class="wf-lname" x="10" y="' + (k * LH + LH / 2 + 4) + '">' + esc(l.name.length > 14 ? l.name.slice(0, 13) + "…" : l.name) + "<title>" + esc(l.name) + "</title></text>";
    });
    edges.forEach(function (e) {
      var x1 = cx(e.from), y1 = cy(e.from), x2 = cx(e.to), y2 = cy(e.to), d, lx, ly, anc = "middle";
      if (e.back) { var yb = Math.max(y1, y2) + NH / 2 + 12 + (n++ % 3) * 7; d = "M" + x1 + " " + (y1 + NH / 2) + " V" + yb + " H" + x2 + " V" + (y2 + NH / 2 + 1); lx = (x1 + x2) / 2; ly = yb - 4; }
      else if (y1 === y2) { d = "M" + (x1 + NW / 2) + " " + y1 + " H" + (x2 - NW / 2 - 1); lx = (x1 + x2) / 2; ly = y1 - 6; }
      else { var xm = (x1 + NW / 2 + x2 - NW / 2) / 2; d = "M" + (x1 + NW / 2) + " " + y1 + " H" + xm + " V" + y2 + " H" + (x2 - NW / 2 - 1); lx = xm + 5; ly = (y1 + y2) / 2 + (y2 > y1 ? -6 : 14); anc = "start"; }
      g += '<path class="wf-edge' + (e.back ? " wf-back" : "") + '" d="' + d + '" marker-end="url(#wfa)"/>' + (e.label ? '<text class="wf-elabel" x="' + lx + '" y="' + ly + '" text-anchor="' + anc + '">' + esc(e.label) + "</text>" : "");
    });
    wf.steps.forEach(function (s) {
      var x = cx(s.id), y = cy(s.id), t = s.type || "step", sh;
      if (t === "decision") sh = '<polygon points="' + x + "," + (y - NH / 2 - 10) + " " + (x + NW / 2) + "," + y + " " + x + "," + (y + NH / 2 + 10) + " " + (x - NW / 2) + "," + y + '"/>';
      else sh = '<rect x="' + (x - NW / 2) + '" y="' + (y - NH / 2) + '" width="' + NW + '" height="' + NH + '" rx="' + (t === "start" || t === "end" ? 25 : 7) + '"/>' + (t === "store" ? '<line x1="' + (x - NW / 2 + 9) + '" y1="' + (y - NH / 2) + '" x2="' + (x - NW / 2 + 9) + '" y2="' + (y + NH / 2) + '"/>' : "");
      var ls = wrapLabel(s.label, t === "decision" ? 15 : 21);
      g += '<g class="wf-node wf-' + t + '">' + sh + ls.map(function (l, k) { return '<text x="' + x + '" y="' + (y + 4 + (k - (ls.length - 1) / 2) * 14) + '" text-anchor="middle">' + esc(l) + "</text>"; }).join("") + "<title>" + esc(s.label + (s.note ? " - " + s.note : "")) + "</title></g>";
    });
    return '<svg class="wf-svg" viewBox="0 0 ' + W + " " + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="Business process flowchart"><defs><marker id="wfa" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" class="wf-arrow"/></marker></defs>' + g + "</svg>";
  }
  function protoSection() {
    var items = (typeof CD !== "undefined" && CD.proto) || [], cur = protoCurrent();
    var h = '<section class="sec" aria-label="Prototype and workflow"><div class="sh"><h2>Prototype &amp; Workflow</h2><span class="small mute">front end: a clickable prototype · back end: the business process as a flowchart</span></div>';
    if (!cur) return h + '<div class="empty">Nothing yet. Say "Prototype F1-2" (or "Prototype project") in the chat: Claude reads the Final Spec, decides front end or back end, and saves it here. Say "Workflow F1-2" for the same thing.</div></section>';
    h += selectCtl("Show", "setProtoSel", protoKey(cur), items.map(function (p) { return [protoKey(p), (p.scope === "project" ? "Whole project" : p.scope + " " + (feat(p.scope) ? feat(p.scope).title : "")) + " · " + PROTO_KIND[p.kind]]; }));
    h += '<div class="row"><b>' + esc(cur.title) + "</b>" + chip(PROTO_KIND[cur.kind], cur.kind === "frontend" ? "blue" : "green") + chip("v" + cur.version) + '<span class="small mute mono">' + esc(cur.file ? "specs/prototypes/" + cur.scope + "/" + cur.kind + "/" + cur.file : "") + "</span></div>" + (cur.summary ? '<div class="sm13">' + esc(cur.summary) + "</div>" : "");
    if (cur.kind === "frontend") {
      h += '<div class="row small mute">Pages: ' + (cur.pages || []).map(function (x) { return '<span class="mono">' + esc(x) + "</span>"; }).join(" · ") + '</div><iframe class="proto-frame" title="' + esc(cur.title) + '" sandbox="allow-scripts" srcdoc="' + esc(cur.html || "") + '"></iframe><div class="hint">A clickable mock-up with fake data, not the real product. It runs in a sandbox: it cannot reach this page or the network.</div>';
    } else {
      h += '<div class="scrollx wf-wrap">' + wfSvg(cur.workflow) + '</div><div class="hint">Rows are who (or which system) does the step; diamonds are decisions and the words on the arrows are the conditions. A dashed arrow goes back to an earlier step (retry or loop).</div>';
    }
    return h + "</section>";
  }
  var FEATURES = {
    head: function () { return { title: "Feature Map", sub: "Start from what the product does. Features nest under their parent, a dependency means \"build this first\", and progress rolls up from the tasks linked to each feature.", act: '<span class="small mute">' + F.nodes.length + " features · " + F.blocked.length + ' blocked</span><button class="btn pri" ' + A("addfeat") + ">+ New feature</button>" }; },
    left: function () { return segCtl("View", "setFmView", P.fmView, [["map", "Map"], ["layers", "Build order"]]) + selectCtl("Status", "setFmStatus", P.fmStatus, [["all", "All"]].concat(FEAT_STATUS.map(function (s) { return [s, FST_LABEL[s]]; }))) + switchCtl("Hide finished features", "togFmDone", P.fmHideDone); },
    center: function () {
      if (!F.nodes.length) return protoSection() + '<section class="sec" aria-label="Feature Map"><div class="sh"><h2>Feature Map</h2></div><div class="empty">No features yet. They appear when Step 7 of the Requirement Clarification flow is done.</div></section>';
      var h;
      if (P.fmView === "layers") {
        h = '<div class="board">' + F.layers.map(function (ids, i) {
          var L = ids.map(feat).filter(function (f) { return f && featVisible(f) && (P.fmStatus === "all" || f.status === P.fmStatus) && !(P.fmHideDone && f.status === "done"); });
          return '<section class="bcol fcol" aria-label="Layer ' + i + '"><div class="ch">' + (i === 0 ? "Build first" : "Layer " + i) + '<span class="n">' + L.length + "</span></div>" + (L.map(fcard).join("") || '<div class="small mute dropnote">Nothing here</div>') + "</section>";
        }).join("") + "</div>" + '<p class="hint">Columns are the build order: a feature sits one layer after the last feature it needs.</p>';
      } else {
        h = '<div class="fmap">' + F.roots.map(fnode).join("") + "</div>" + '<p class="hint">Nesting = parent and sub-feature. "needs F1-1" = build F1-1 first. A feature is blocked while a feature it needs is not done.</p>';
      }
      h = protoSection() + '<section class="sec" aria-label="Feature Map"><div class="sh"><h2>Feature Map</h2><span class="small mute">' + F.nodes.length + " features · " + (P.fmView === "layers" ? "build order" : "nested by parent") + "</span></div>" + h + "</section>";
      var ev = (D.feature_events || []).slice(-8).reverse();
      h += '<section class="sec" aria-label="Feature history"><div class="sh"><h2>Feature history</h2></div>' + (ev.length ? '<div class="scrollx"><table>' + ev.map(function (e) { return '<tr><td class="small">' + esc(e.at) + '</td><td class="mono">' + esc(e.entity) + '</td><td class="small">' + esc(e.note || e.kind) + '</td><td class="small">' + esc(e.who) + "</td></tr>"; }).join("") + "</table></div>" : '<div class="hint">No feature changes recorded yet.</div>') + "</section>";
      return h;
    },
    right: function () {
      var f = feat(S.sel.features) || F.nodes[0]; if (!f) return "";
      var tl = f.task_ids.map(task).filter(Boolean), kids = f.children.map(feat);
      var h = '<div class="rt-h">Selected feature</div><div class="row"><span class="mono small mute">' + esc(f.id) + "</span>" + fChip(f.status) + chip("layer " + f.layer) + pendMark(f.id) + "</div>" +
        '<h2 class="serif" style="font-size:18px;line-height:1.4">' + esc(f.title) + "</h2>" + (f.summary ? '<div class="sm13">' + esc(f.summary) + "</div>" : "") +
        (f.blocked_by.length ? '<div class="warnbar">Blocked by ' + f.blocked_by.map(esc).join(", ") + "</div>" : "") +
        '<div class="pg">' + bar(f.progress, true) + f.progress + "%</div>" +
        '<div class="kv"><div>Parent</div><div>' + (f.parent_id ? '<a href="#features" ' + A("selFeat", f.parent_id) + ">" + esc(f.parent_id) + "</a>" : "-") + "</div><div>Spec</div><div class=\"mono\">" + esc(f.spec_id || "-") + "</div><div>Request</div><div>" + (f.request_id ? '<a href="#request" ' + A("selReq", f.request_id) + ">" + esc(f.request_id) + "</a>" : "-") + "</div></div>";
      h += '<label class="fld">Status<select ' + A("setFeatStatus", f.id) + ">" + FEAT_STATUS.map(function (s) { return '<option value="' + s + '"' + (f.status === s ? " selected" : "") + ">" + FST_LABEL[s] + "</option>"; }).join("") + "</select></label>";
      var pw = ((typeof CD !== "undefined" && CD.proto) || []).filter(function (p) { return p.scope === f.id; });
      h += '<div class="rt-h">Prototype &amp; Workflow</div>' + (pw.length ? pw.map(function (p) { return '<div class="li"><a href="#features" ' + A("setProtoSel", protoKey(p)) + ">" + PROTO_KIND[p.kind] + '</a><span class="sm13" style="flex:1">' + esc(p.title) + "</span>" + chip("v" + p.version) + "</div>"; }).join("") : '<div class="hint">None yet. Say "Prototype ' + esc(f.id) + '" in the chat.</div>');
      h += '<div class="rt-h">Needs (build first)</div>' + (f.deps.length ? f.deps.map(function (d) { var x = feat(d); return '<div class="li"><a href="#features" ' + A("selFeat", d) + ">" + esc(d) + "</a><span class=\"sm13\" style=\"flex:1\">" + esc(x ? x.title : "") + '</span><button class="btn sm" ' + A("unlinkDep", [f.id, d]) + ' aria-label="Remove dependency on ' + esc(d) + '">✕</button></div>'; }).join("") : '<div class="hint">Nothing.</div>');
      h += '<div class="rt-h">Needed by</div>' + (f.needed_by.length ? f.needed_by.map(function (d) { var x = feat(d); return '<div class="li"><a href="#features" ' + A("selFeat", d) + ">" + esc(d) + "</a><span class=\"sm13\">" + esc(x ? x.title : "") + "</span></div>"; }).join("") : '<div class="hint">Nothing.</div>');
      h += '<div class="rt-h">Tasks (' + f.n_done + "/" + f.n_tasks + ' done)</div>' + (tl.length ? tl.map(function (t) { return '<div class="li"><a href="#main" ' + A("selTask", ["main", t.id]) + ">" + t.id + '</a><span class="sm13" style="flex:1">' + esc(t.title) + "</span>" + stChip(t.status) + (f.own_tasks.indexOf(t.id) >= 0 ? '<button class="btn sm" ' + A("unlinkTask", [f.id, t.id]) + ' aria-label="Unlink ' + t.id + '">✕</button>' : "") + "</div>"; }).join("") : '<div class="hint">No tasks linked yet.</div>');
      if (kids.length) h += '<div class="rt-h">Sub-features</div>' + kids.map(function (k) { return '<div class="li"><a href="#features" ' + A("selFeat", k.id) + ">" + esc(k.id) + '</a><span class="sm13" style="flex:1">' + esc(k.title) + "</span>" + fChip(k.status) + "</div>"; }).join("");
      h += '<div class="rt-h">Actions</div><div class="row"><button class="btn sm" ' + A("addSub", f.id) + ">+ Sub-feature</button><button class=\"btn sm\" " + A("addDep", f.id) + ">+ Needs…</button><button class=\"btn sm\" " + A("linkTask", f.id) + ">Link task…</button></div>" +
        '<div class="row"><button class="btn sm" ' + A("featRemove", f.id) + ">Delete</button></div>";
      return h + noteBox(f.id);
    }
  };

  // ---------- Software Factory: progress stepper and Requirement Clarification (read-only, driven from the chat) ----------
  var FD = D.factory || { meta: { steps: [], skill_catalog: [] }, requirements: [] }, FM = FD.meta;
  var CD = FD.code || { proto: [] };
  var CFS = { todo: ["Not done yet", "gray"], doing: ["In progress", "blue"], done: ["Done", "green"], stale: ["Needs redo", "amber"] };
  var CHAT = {
    1: ["Start Step 1", "The requirement is: (paste your requirement)"],
    2: ["Start Step 2", "Q1 answer: ...", "Skip Q2", "Step 2 done"],
    3: ["Start Step 3", "Use /set-acceptance-criteria to draft the acceptance criteria", "Confirm AC-3 / Drop AC-4 / Confirm all criteria", "Step 3 done"],
    4: ["Start Step 4", "Combine the requirement, the grill answers and the criteria into a spec", "Change section 2 of the spec to ..."],
    5: ["Start Step 5", "Review the current spec", "Adopt suggestion 2 / Dismiss suggestion 3", "Step 5 done"],
    6: ["Start Step 6", "Make the Final Spec from the latest spec", "Approve Final Spec"],
    7: ["Make the Feature Map and the Architecture", "Change feature F1-2 to ...", "Approve design"],
    8: ["Expand the Job Cards and the Timeline", "Delay T-103 by 2 days", "Step 8 done"]
  };
  var TABLES = { 1: "cf_steps (document hash)", 2: "cf_qa", 3: "cf_criteria", 4: "cf_steps (document hash, version)", 5: "cf_reviews", 6: "cf_steps, specs", 7: "features, feature_deps, arch_*, cf_links", 8: "tasks, task_deps, feature_tasks, cf_links" };
  var SHORT = { "Architecture + Feature Map": "Arch + Map", "Acceptance Criteria": "Acceptance", "Job Cards + Timeline": "Jobs + Timeline", "Requirement Input": "Requirement" };
  function curFReq() { var rs = FD.requirements; return byId(rs, P.req) || rs[0] || null; }
  function stepOf(r, n) { return r.steps[n - 1]; }
  // no requirement yet: an empty one, for display only, so the page still lists the steps in order (nothing is stored)
  var BLANK = { id: "", title: "No requirement yet", blank: true, current: 1, done_n: 0, round: 0, docs: {}, qa: [], criteria: [], reviews: [], features: [], diagrams: [], jobs: [],
    steps: FM.steps.map(function (m) { return { n: m.n, title: m.title, status: "todo", skills: m.default_skills || [], version: 0 }; }) };
  var NEWREQ = "New requirement: <title>";
  function reqView() { return curFReq() || BLANK; }
  function sayFirst(r, n) { return r.blank && n === 1 ? NEWREQ : CHAT[n][0]; }

  function stepperHtml() {
    var r = route() === "req" ? reqView() : curFReq(); if (!r || !FM.steps.length) return "";
    var cur = stepOf(r, r.current), ck = CFS[cur.status];
    return '<nav class="fstep' + (route() === "req" ? " sticky" : "") + '" aria-label="Requirement progress"><div class="fs-h">' + (r.id ? '<b class="mono">' + esc(r.id) + "</b>" : "") + '<span class="fs-t">' + esc(r.title) + "</span>" +
      chip(r.done_n + " / 8 done", r.done_n === 8 ? "green" : "blue") + '<span class="sp"></span><span class="small mute" role="status">Now: Step ' + cur.n + " · " + esc(cur.title) + " · " + ck[0] + "</span></div>" +
      '<ol class="fs-track">' + r.steps.map(function (s) {
        var on = s.n === r.current;
        return '<li class="fs-n fs-' + s.status + (on ? " cur" : "") + '"' + (on ? ' aria-current="step"' : "") + '><a href="#req" ' + A("gostep", s.n) + ' aria-label="Step ' + s.n + " " + esc(s.title) + ", " + CFS[s.status][0] + '"><span class="fs-dot">' + (s.status === "done" ? "✓" : s.n) +
          '</span><span class="fs-lb"><b>Step ' + s.n + "</b><span>" + esc(SHORT[s.title] || s.title) + "</span></span></a></li>";
      }).join("") + "</ol></nav>";
  }

  function skillRow(r, n) {              // read-only: skills are changed from the chat; Step 1 uses none
    if (n === 1) return "";
    var s = stepOf(r, n);
    return '<div class="fsk"><span class="small mute">Skills</span>' + (s.skills.length ? s.skills.map(function (x) { return chip(x, "purple"); }).join(" ") : '<span class="small mute">none</span>') + "</div>";
  }
  function docView(r, n, empty) { return r.docs[n] ? '<pre class="fdoc">' + esc(r.docs[n]) + "</pre>" : '<div class="hint">' + esc(empty) + "</div>"; }
  function verLine(s) { return s.hash ? '<div class="small mute">v' + s.version + " · " + esc(s.hash) + " · " + esc(s.path || "") + "</div>" : ""; }

  var FBODY = {
    1: function (r, s) { return docView(r, 1, "Nothing here yet. Say \"Start Step 1\" in the chat and paste the requirement.") + verLine(s); },
    2: function (r, s) {
      var ans = r.qa.filter(function (q) { return q.status === "answered"; }).length;
      return '<div class="row">' + chip("Answered " + ans + " / " + r.qa.length, ans && ans === r.qa.length ? "green" : "blue") + "</div>" + (r.qa.map(function (q) {
        return '<div class="inner sm13"><div class="row"><b>Q' + q.seq + "</b>" + chip(q.status === "answered" ? "Answered" : q.status === "skipped" ? "Skipped" : "Open", q.status === "answered" ? "green" : q.status === "skipped" ? "gray" : "amber") + "</div><div>" + esc(q.question) + "</div>" +
          (q.recommend ? '<div class="small mute">Claude recommends: ' + esc(q.recommend) + "</div>" : "") + (q.status === "answered" ? "<div>Answer: " + esc(q.answer) + "</div>" : "") + "</div>";
      }).join("") || '<div class="hint">No questions yet. Claude asks one question at a time (grill-me).</div>');
    },
    3: function (r, s) {
      var live = r.criteria.filter(function (c) { return c.status !== "dropped"; }), conf = live.filter(function (c) { return c.status === "confirmed"; }).length, mx = FM.max_criteria || 20;
      var h = '<div class="row">' + chip("Confirmed " + conf + " / " + live.length, live.length && conf === live.length ? "green" : "blue") + chip("Max " + mx, "gray") + "</div>";
      [["functional", "Functional"], ["system", "System"]].forEach(function (kd) {
        var items = r.criteria.filter(function (c) { return c.kind === kd[0]; });
        h += '<div class="fgrp"><div class="set-h" style="margin:8px 0 0">' + kd[1] + " (" + items.filter(function (c) { return c.status !== "dropped"; }).length + ")</div>" + (items.map(function (c) {
          return '<div class="li' + (c.status === "dropped" ? " fdrop" : "") + '"><b class="mono sm13">' + esc(c.id) + '</b><div style="flex:1" class="sm13">' + esc(c.text) + "</div>" + chip(c.status === "confirmed" ? "Confirmed" : c.status === "dropped" ? "Dropped" : "To confirm", c.status === "confirmed" ? "green" : c.status === "dropped" ? "gray" : "amber") + "</div>";
        }).join("") || '<div class="hint">(none)</div>') + "</div>";
      });
      return h;
    },
    4: function (r, s) {
      var ans = r.qa.filter(function (q) { return q.status === "answered"; }).length, live = r.criteria.filter(function (c) { return c.status !== "dropped"; }).length;
      return '<div class="row small mute">Built from: ' + chip("Requirement " + (r.docs[1] ? "✓" : "-"), r.docs[1] ? "green" : "gray") + chip("Grill " + ans + " answers", "blue") + chip("Criteria " + live, "blue") + "</div>" + docView(r, 4, "No spec yet.") + verLine(s);
    },
    5: function (r, s) {
      var rounds = [], h = "", spec = stepOf(r, 4);
      r.reviews.forEach(function (x) { if (rounds.indexOf(x.round) < 0) rounds.push(x.round); });
      h += '<div class="row">' + chip("Reviewing Spec v" + spec.version, "gray") + chip(rounds.length ? "Round " + r.round : "No review yet", "blue") + chip("Open " + r.reviews.filter(function (x) { return x.status === "open" || x.status === "adopted"; }).length, "amber") + "</div>";
      var SEV = { must: ["Must fix", "terra"], should: ["Should fix", "blue"], nit: ["Nit", "gray"] }, RS = { open: ["Open", "amber"], adopted: ["Adopted, not in the spec yet", "blue"], applied: ["In the spec", "green"], dismissed: ["Dismissed", "gray"] };
      rounds.forEach(function (rd) {
        h += '<div class="set-h" style="margin:8px 0 0">Round ' + rd + "</div>" + r.reviews.filter(function (x) { return x.round === rd; }).map(function (x) {
          return '<div class="li"><b class="mono sm13">#' + x.id + "</b>" + chip(SEV[x.severity][0], SEV[x.severity][1]) + '<div style="flex:1" class="sm13">' + esc(x.body) + (x.source_skill ? ' <span class="small mute">· ' + esc(x.source_skill) + "</span>" : "") + "</div>" + chip(RS[x.status][0], RS[x.status][1]) + "</div>";
        }).join("");
      });
      if (!rounds.length) h += '<div class="hint">No findings yet. Ask Claude to review the spec; adopted findings are written into the spec, then the next round runs until nothing is open.</div>';
      return h + (r.docs[4] ? '<details><summary class="small">Show the current spec (v' + spec.version + ")</summary><pre class=\"fdoc\">" + esc(r.docs[4]) + "</pre></details>" : "");
    },
    6: function (r, s) {
      var h = docView(r, 6, "No Final Spec yet.") + verLine(s);
      if (s.status === "done") h += '<div class="row">' + chip("Approved · Feature Map exported", "green") + '<a class="btn" href="#features">Open the Feature Map</a></div>';
      else if (s.status === "doing") h += '<div class="hint">' + (s.hash ? "Ready. Say \"Approve Final Spec\" in the chat to approve it." : "Ask Claude to make the Final Spec first.") + "</div>";
      return h;
    },
    7: function (r, s) {
      var cov = {}, live = r.criteria.filter(function (c) { return c.status !== "dropped"; });
      r.features.forEach(function (f) { (f.ac || []).forEach(function (a) { cov[a] = 1; }); });
      var h = '<div class="grid"><div><div class="set-h" style="margin:0 0 6px">Feature Map (' + r.features.length + ")</div>" + (r.features.map(function (f) {
        return '<div class="li"><b class="mono sm13">' + esc(f.id) + '</b><div style="flex:1" class="sm13">' + esc(f.title) + (f.up.length ? ' <span class="small mute">needs ' + esc(f.up.join(", ")) + "</span>" : "") + "</div>" + (f.ac || []).map(function (a) { return chip(a, "gray"); }).join(" ") + "</div>";
      }).join("") || '<div class="hint">No Feature Map yet</div>') + '</div><div><div class="set-h" style="margin:0 0 6px">Architecture (' + r.diagrams.length + ")</div>" + (r.diagrams.map(function (d) {
        return '<div class="li"><b class="mono sm13">' + esc(d.id) + '</b><div style="flex:1" class="sm13">' + esc(d.title) + '<div class="small mute">' + d.nodes + " boxes · " + d.edges + " arrows" + (d.skill ? " · " + esc(d.skill) : "") + "</div></div></div>";
      }).join("") || '<div class="hint">No diagram yet</div>') + "</div></div>";
      h += '<div class="row">' + chip("Criteria covered " + live.filter(function (c) { return cov[c.id]; }).length + " / " + live.length, live.length && live.every(function (c) { return cov[c.id]; }) ? "green" : "amber") + (r.features.length ? '<a href="#features">Feature Map</a>' : "") + (r.diagrams.length ? '<a href="#arch">Architecture</a>' : "") + "</div>";
      if (s.status === "done") h += '<div class="row">' + chip("Approved · Job Cards expanded", "green") + "</div>";
      else if (s.status === "doing") h += '<div class="hint">' + (r.features.length && r.diagrams.length ? "Ready. Say \"Approve design\" in the chat." : "Needs both a Feature Map and an Architecture diagram before it can be approved.") + "</div>";
      return h;
    },
    8: function (r, s) {
      var jobs = r.jobs, h = "";
      if (jobs.length) {
        var a = Math.min.apply(null, jobs.map(function (j) { return dnum(j.start_date); })), b = Math.max.apply(null, jobs.map(function (j) { return dnum(j.end_date); })), span = b - a + 1;
        h += '<div class="fgantt" role="table" aria-label="Job Card schedule">' + jobs.map(function (j) {
          return '<div class="fg-row" role="row"><span class="mono">' + esc(j.id) + '</span><span class="fg-t">' + esc(j.title) + '<span class="small mute"> · ' + esc(j.stage) + (j.skill ? " · " + esc(j.skill) : "") + (j.deps.length ? " · after " + esc(j.deps.join(", ")) : "") + '</span></span><span class="fg-track"><i class="fg-bar" style="left:' + ((dnum(j.start_date) - a) / span * 100).toFixed(2) + "%;width:" + ((dnum(j.end_date) - dnum(j.start_date) + 1) / span * 100).toFixed(2) + '%"></i></span><span class="small mute">' + md(j.start_date) + "–" + md(j.end_date) + "</span></div>";
        }).join("") + "</div>";
        h += '<div class="row">' + chip(jobs.length + " Job Cards", "blue") + '<a href="#main">Board</a><a href="#timeline">Timeline</a></div>';
      } else h += '<div class="hint">No Job Cards yet. After the design is approved, Claude expands the Feature Map and Architecture into Job Cards (skill, prerequisites, working days) and schedules the Timeline.</div>';
      return h;
    }
  };

  function fbox(r, m) {
    var s = stepOf(r, m.n), st = s.status, ck = CFS[st], prev = m.n > 1 ? stepOf(r, m.n - 1) : null;
    var h = '<section class="sec fbox fb-' + st + (S.fsel === m.n ? " sel" : "") + '" id="fbox-' + m.n + '" aria-label="Step ' + m.n + " " + esc(m.title) + '"><div class="sh"><h2><span class="num">' + m.n + "</span>" + esc(m.title) + "</h2>" + chip(ck[0], ck[1]) +
      (s.version ? chip("v" + s.version, "gray") : "") + '<span class="sp"></span><button class="btn sm" ' + A("selstep", m.n) + ' aria-label="About Step ' + m.n + '">About</button></div>';
    if (st === "todo") {
      var blocked = prev && prev.status !== "done" && m.n !== 7;
      h += '<div class="inner mute">Not done yet. ' + (blocked ? "Finish Step " + (m.n - 1) + " first." : (m.n === 7 ? "It starts by itself when you approve the Final Spec in Step 6." : "Say \"" + esc(sayFirst(r, m.n)) + "\" in the chat.")) + "</div>" + skillRow(r, m.n);
    } else h += skillRow(r, m.n) + FBODY[m.n](r, s);
    return h + '<div class="hint fhint">Driven from the chat: say \"' + esc(sayFirst(r, m.n)) + '\". Writes to ' + esc(D.db_name) + ".</div></section>";
  }

  (function () { var r0 = curFReq(); if (r0 && r0.current > 1) S.scrollTo = r0.current; })();      // open at the current step
  var REQ = {
    head: function () { return { title: "Requirement Clarification", sub: "One requirement, eight steps, one box per step. Every step is driven from the chat; this page shows the result." }; },
    left: function () { var rs = FD.requirements; return rs.length > 1 ? selectCtl("Requirement", "setReq", (curFReq() || {}).id, rs.map(function (r) { return [r.id, r.id + " " + r.title]; })) : ""; },
    center: function () {
      var r = reqView();
      return FM.steps.map(function (m) { return fbox(r, m); }).join("");
    },
    right: function () {
      var r = reqView();
      var n = S.fsel || r.current, m = FM.steps[n - 1], s = stepOf(r, n), ck = CFS[s.status], cat = {};
      FM.skill_catalog.forEach(function (c) { cat[c.name] = c; });
      return '<div class="rt-h">Step ' + n + " · " + esc(m.title) + '</div><div class="row">' + chip(ck[0], ck[1]) + (r.id ? chip(r.id, "gray") : "") + "</div>" +
        '<div class="rt-sec"><h2>What this step does</h2><div class="sm13">' + esc(m.how) + "</div></div>" +
        (n === 1 ? "" : '<div class="rt-sec"><h2>Skills used</h2>' + (s.skills.map(function (x) { var c = cat[x]; return '<div class="inner sm13"><b class="mono">' + esc(x) + "</b>" + (c ? "<br>" + esc(c.desc) : "") + "</div>"; }).join("") || '<div class="hint">No skill selected.</div>') + "</div>") +
        '<div class="rt-sec"><h2>Output</h2>' + (s.path ? '<div class="mono small" style="word-break:break-all">' + esc(s.path) + '</div><div class="small mute">v' + s.version + " · " + esc(s.hash || "") + " · " + esc((s.updated_at || "").slice(0, 16)) + "</div>" : '<div class="hint">Nothing yet</div>') + '<div class="small mute">Writes tables: ' + esc(TABLES[n]) + "</div></div>" +
        '<div class="rt-sec"><h2>Say this in the chat</h2>' + (r.blank && n === 1 ? [NEWREQ] : []).concat(CHAT[n]).map(function (c) { return '<div class="inner sm13">' + esc(c) + "</div>"; }).join("") + "</div>";
    }
  };

  // ---------- page: Architecture (the agent draws; you choose the skills) ----------
  function segSvg(kind, x1, y1, x2, y2, arrow, cls, label) {                // one small svg per segment; the line is drawn in the middle
    var id = "m" + (++segSvg.n), L, T, W, H, ln, d, cut = arrow ? 8 : 0;
    if (kind === "h") { L = Math.min(x1, x2); T = y1 - 4; W = Math.max(Math.abs(x2 - x1), 1); H = 8; d = x2 >= x1 ? 1 : -1; ln = [x1 - L, 4, x2 - L - d * cut, 4]; }
    else { L = x1 - 4; T = Math.min(y1, y2); W = 8; H = Math.max(Math.abs(y2 - y1), 1); d = y2 >= y1 ? 1 : -1; ln = [4, y1 - T, 4, y2 - T - d * cut]; }
    return '<svg class="seg-svg ' + (cls || "") + '" style="left:' + L + "px;top:" + T + "px;width:" + W + "px;height:" + H + 'px" viewBox="0 0 ' + W + " " + H + '"' + (label ? ' role="img" aria-label="' + esc(label) + '"' : ' aria-hidden="true"') + ">" +
      (arrow ? '<defs><marker id="' + id + '" markerWidth="8" markerHeight="8" refX="0" refY="4" orient="auto" markerUnits="userSpaceOnUse"><path class="ah" d="M0 0L8 4L0 8z"/></marker></defs>' : "") +
      '<line x1="' + ln[0] + '" y1="' + ln[1] + '" x2="' + ln[2] + '" y2="' + ln[3] + '"' + (arrow ? ' marker-end="url(#' + id + ')"' : "") + "/></svg>";
  }
  segSvg.n = 0;
  function archCanvas(d) {
    var pos = {}, W = 0, H = 0, svgs = "", lbls = "";
    d.nodes.forEach(function (n) { pos[n.id] = { x: 24 + 200 * n.col, y: n.y - 32, cy: n.y }; W = Math.max(W, pos[n.id].x + AW + 24); H = Math.max(H, n.y + 32 + 48); });
    var nm = {}; d.nodes.forEach(function (n) { nm[n.id] = n.id + " " + n.name; });
    var elbow = {}; d.edges.forEach(function (e) { var a = pos[e.src], b = pos[e.dst]; if (a && b && a.x !== b.x && a.y !== b.y) (elbow[e.src] = elbow[e.src] || []).push(e); });
    var cnt = {};
    d.edges.forEach(function (e) {
      var a = pos[e.src], b = pos[e.dst]; if (!a || !b) return;
      var cls = e.style === "dashed" ? "dash" : "", lab = "From " + nm[e.src] + " to " + nm[e.dst] + (e.label ? " (" + e.label + ")" : "");
      if (a.x === b.x) {                                                     // same column: vertical
        var down = a.y < b.y, pair = d.edges.some(function (o) { return o.src === e.dst && o.dst === e.src; }), xl = a.x + Math.round(AW * (pair ? (down ? 1 / 3 : 2 / 3) : 1 / 2));
        var y1 = down ? a.y + AH : a.y, y2 = down ? b.y - 1 : b.y + AH + 1;
        svgs += segSvg("v", xl, y1, xl, y2, true, cls, lab);
        if (e.label) lbls += '<span class="albl" style="top:' + Math.round((y1 + y2) / 2 - 8) + "px;left:" + (pair && down ? xl - 8 : xl + 8) + "px" + (pair && down ? ";transform:translateX(-100%)" : "") + '">' + esc(e.label) + "</span>";
      } else if (a.y === b.y && b.x > a.x) {                                 // same row: straight horizontal
        var xs = a.x + AW, xt = b.x - 1; svgs += segSvg("h", xs, a.cy, xt, a.cy, true, cls, lab);
        if (e.label) lbls += '<span class="albl" style="top:' + (a.cy - 24) + "px;left:" + Math.round((xs + xt) / 2) + 'px;transform:translateX(-50%)">' + esc(e.label) + "</span>";
      } else {                                                               // otherwise: horizontal, vertical, horizontal
        var L = (elbow[e.src] || []).slice().sort(function (p, q) { return pos[p.dst].cy - pos[q.dst].cy; }), idx = L.indexOf(e), k = L.length;
        var ys = a.y + Math.round(AH * (idx + 1) / (k + 1)), xs2 = a.x + AW, xt2 = b.x - 1, yt = b.cy; cnt[e.src] = (cnt[e.src] || 0); var xv = xs2 + 26 + 14 * cnt[e.src]++;
        svgs += segSvg("h", xs2, ys, xv, ys, false, cls) + segSvg("v", xv, ys, xv, yt, false, cls) + segSvg("h", xv, yt, xt2, yt, true, cls, lab);
        if (e.label) lbls += '<span class="albl" style="top:' + (yt - 24) + "px;left:" + (xv + 6) + 'px">' + esc(e.label) + "</span>";
      }
    });
    var nodes = d.nodes.map(function (n) { var p = pos[n.id]; return '<button class="anode k-' + n.kind + '" style="left:' + p.x + "px;top:" + p.y + 'px" aria-pressed="' + (S.archNode === n.id) + '" ' + A("archnode", n.id) + "><b>" + esc(n.id + " " + n.name) + "</b></button>"; }).join("");
    return '<div class="scrollx dagwrap"><div class="archbox" style="width:' + Math.max(W, 996) + "px;height:" + Math.max(H, 300) + 'px">' + svgs + lbls + nodes + "</div></div>";
  }
  function pendInfra() { return AR.infra_updates.filter(function (u) { return u.status === "pending"; }); }
  var VERD = { ok: ["Fits", "green"], ok_optimize: ["Fits, can improve", "amber"], adjust: ["Needs adjustment", "amber"], gap: ["Gap", "pink"] };
  function impact() {
    var pend = pendInfra(), ids = pend.map(function (u) { return u.component_id; }), d = AR.diagrams[0]; if (!d || !ids.length) return "";
    var nodes = d.nodes.filter(function (n) { return ids.indexOf(n.infra_id) >= 0; }).map(function (n) { return n.id + " " + n.name; });
    var ass = d.assessments.filter(function (a) { return a.infra_ids.some(function (i) { return ids.indexOf(i) >= 0; }); }).map(function (a) { return a.feature_id; });
    return "Applying will affect diagram boxes " + (nodes.join(", ") || "-") + " and the assessments of " + (ass.join(", ") || "-") + ".";
  }
  function assetSelected(a) {                                       // selection after the basket is applied
    var s = !!a.selected;
    B.ops().forEach(function (o) { if (o.op !== "asset.select") return; if (a.kind === "reference") { if (o.id === a.id) s = o.selected !== false; } else if (o.kind === a.kind) s = o.id === a.id; });
    return s;
  }
  function skillList(list, kind, title, sub) {
    return setH(title) + '<div class="small mute" style="margin-bottom:6px">' + esc(sub) + "</div>" + list.map(function (a) {
      var on = assetSelected(a), isRef = kind === "reference";
      return '<button class="skillcard pick' + (on ? " on" : "") + '" aria-pressed="' + on + '" ' + A("pickAsset", [a.id, kind, on]) + '><div class="row"><span class="n">' + (isRef ? "" : "/") + esc(a.name) + "</span><span class=\"sp\"></span>" + chip(on ? (isRef ? "On" : "Selected") : (isRef ? "Off" : "Use"), on ? "green" : "gray") + '</div><div class="d">' + esc(a.note || "") + "</div></button>";
    }).join("");
  }
  var ARCH = {
    head: function () { return { title: "Architecture", sub: "The agent designs and draws the architecture. You only choose which drawing skill and which system-design skill it uses.", act: '<button class="btn" ' + A("addop", [{ op: "arch.reassess" }, "Reassess stale features"]) + ">Reassess</button><button class=\"btn pri\" " + A("designArch") + ">Ask agent to design</button>" }; },
    left: function () {
      var refs = AR.assets.filter(function (a) { return a.kind === "reference"; });
      return skillList(AR.drawing_skills, "drawing_skill", "Drawing skill", "Used to draw the diagram") + '<div class="settings" style="margin-top:4px">' + skillList(AR.design_skills, "design_skill", "System-design skill", "Used to design and assess (default /plan-system-design)") + "</div>" +
        '<div class="settings" style="margin-top:4px">' + skillList(refs, "reference", "References", "Read while designing and assessing") + "</div>";
    },
    center: function () {
      var d = AR.diagrams[0], h = "", ds = AR.design_skills.filter(assetSelected)[0], dr = AR.drawing_skills.filter(assetSelected)[0];
      if (d) {
        h += '<section class="sec" aria-label="Architecture diagram"><div class="sh"><h2>' + esc(d.title) + "</h2>" + chip("drawn with /" + (d.skill || (dr && dr.name) || "diagram-design"), "blue") + chip("v" + d.version) + "</div>" +
          '<div class="row"><span class="small mute">Designed with /' + esc(ds ? ds.name : "plan-system-design") + " · next drawing with /" + esc(dr ? dr.name : "diagram-design") + '</span><span class="sp"></span><button class="btn sm" ' + A("addop", [{ op: "arch.redraw", diagram: d.id }, "Ask the agent to redraw " + d.id + " with /" + (dr ? dr.name : "diagram-design")]) + ">Ask agent to redraw</button></div>" +
          '<div class="legend"><span><i class="k-self" style="border:1px solid"></i>Ours</span><span><i class="k-infra" style="border:1px solid"></i>Company infra</span><span><i class="k-external" style="border:1px solid"></i>External</span><span>Dashed = retry path</span></div>' + archCanvas(d) +
          '<p class="hint">This diagram is read-only. To change it, ask the agent in the Cowork chat or press "Ask agent to design" / "Ask agent to redraw". Boxes show only the outline. Click a box to see its details and the feature assessments that use it.</p></section>';
      } else h += '<section class="sec"><div class="empty">No diagram yet. Press "Ask agent to design".</div></section>';
      var pend = pendInfra(), imp = impact(), L = AR.last_sync;
      h += '<section class="sec" aria-label="Company infra reference"><div class="sh"><h2>Company infra reference</h2>' + chip(L ? "Last sync " + md(L.at) + " " + L.at.slice(11, 16) : "Not synced") + '</div><div class="hint">Assessments read this list. When company infra changes, sync it here, then reassess the affected features.</div><div class="scrollx"><table style="min-width:720px"><tr><th>Component</th><th>Provider</th><th>Version</th><th>Updated</th><th>Change</th><th>Status</th></tr>' +
        AR.infra.map(function (i) {
          var u = pend.filter(function (x) { return x.component_id === i.id; })[0];
          return "<tr><td><b>" + esc(i.name) + "</b></td><td>" + esc(i.provider || "-") + "</td><td>" + esc(u ? u.new_version : i.version) + "</td><td>" + md(u ? u.new_updated_on : i.updated_on) + "</td><td>" + esc(u ? u.change_note : "-") + "</td><td>" + (u ? chip("Update", "amber") + ' <button class="btn sm" ' + A("diff", u.component_id) + ">View diff</button>" : chip("Synced", "green")) + "</td></tr>";
        }).join("") + "</table></div>" + (imp ? '<div class="warnbar">' + esc(imp) + "</div>" : "") +
        '<div class="row"><button class="btn" ' + A("infrasync") + '>Sync from infra catalog</button><button class="btn pri" ' + A("addop", [{ op: "infra.apply" }, "Apply all infra updates"]) + (pend.length ? "" : " disabled") + ">Apply updates to reference</button></div></section>";
      return h;
    },
    right: function () {
      var d = AR.diagrams[0], h = "";
      if (S.diff) {
        var u = pendInfra().filter(function (x) { return x.component_id === S.diff; })[0], c = byId(AR.infra, S.diff);
        if (u && c) h += '<div class="rev"><div class="rt-h">' + esc(c.name) + ' diff</div><div class="sm13">' + esc(c.version) + " → " + esc(u.new_version) + '</div><div class="sm13"><b>What changed</b><br>' + esc(u.change_note || "-") + '</div><div class="sm13"><b>Boxes and features affected</b><br>' + esc(impact()) + '</div><button class="btn sm" ' + A("diff", null) + ">Close diff</button></div>";
      }
      if (d && !S.archNode) h += '<div class="hint">Click a box in the diagram to see its details here.</div>';
      h += '<div class="rt-h">Feature assessments</div><div class="hint">For each feature, the agent checks whether the diagram has a matching component and whether company infra can support it.</div>';
      if (S.archNode && d) { var n = byId(d.nodes, S.archNode); if (n) h += '<div class="inner sm13"><b>' + esc(n.id + " " + n.name) + "</b> " + chip({ self: "Ours", infra: "Company infra", external: "External" }[n.kind] || n.kind, { self: "blue", infra: "amber", external: "gray" }[n.kind]) + "<br>" + (n.descr ? esc(n.descr) : '<span class="mute">No details recorded for this box.</span>') + '<div class="row" style="margin-top:6px"><button class="btn sm" ' + A("archnode", n.id) + ">Clear selection</button></div></div>"; }
      var ass = d ? d.assessments : [];
      h += ass.map(function (a) {
        var v = VERD[a.verdict] || [a.verdict, "gray"], hit = S.archNode && a.node_ids.indexOf(S.archNode) >= 0;
        return '<div class="rev"' + (hit ? ' style="border-color:var(--accent)"' : "") + '><div class="row"><b class="sm13">' + esc(a.feature_id + " " + (a.ftitle || "")) + "</b>" + chip(v[0], v[1]) + (a.stale ? chip("Stale", "terra") : "") + '</div><div class="small mute">Maps to ' + esc(a.node_ids.map(function (i) { var n = d && byId(d.nodes, i); return i + (n ? " " + n.name : ""); }).join(", ") || "-") + '</div><div class="sm13">' + esc(a.rationale) + "</div></div>";
      }).join("") || '<div class="hint">No assessments yet.</div>';
      return h;
    }
  };

  // ---------- page: Report ----------
  var REPORT = {
    head: function () { return { title: "Project report", sub: "As of " + D.report.as_of + ", generated from the task data in the database.", act: '<button class="btn" ' + A("addop", [{ op: "report.refresh" }, "Regenerate the report (dist/report.md)"]) + ">Export Markdown</button><button class=\"btn\" " + A("addop", [{ op: "view.refresh" }, "Rebuild the view"]) + ">Rebuild view</button>" }; },
    left: function () { return segCtl("Completion method", "setAlgo", P.algo, [["average", "Simple average"], ["weighted", "Weighted by days"]]) + '<div class="hint">Both results are already in the data; switching only changes what is shown.</div>' + switchCtl("Show other reminders", "togRem", P.showRem); },
    center: function () {
      var Rp = D.report, k = Rp.kpi, w = P.algo === "weighted", comp = w ? k.completion_weighted : k.completion_average;
      var h = '<div class="row" style="align-items:stretch">' + [[comp + "%", "Overall completion (" + k.total + " tasks, " + (w ? "weighted by working days" : "simple average") + ")"], [k.done + " / " + k.total, "Tasks done (" + k.review + " in Review)"], [k.expected_finish ? md(k.expected_finish) : "-", "Expected finish (" + (k.on_track ? "on track" : "behind") + ")"], [k.risks + "", "Risks (see Risks and blockers)"]].map(function (x) { return '<div class="kpi"><div class="v">' + esc(x[0]) + '</div><div class="l">' + esc(x[1]) + "</div></div>"; }).join("") + "</div>";
      h += '<section class="sec" aria-label="Progress by stage"><div class="sh"><h2>Progress by stage</h2></div>' + Rp.stages.map(function (s) { var p = w ? s.pct_weighted : s.pct_average; return '<div class="srow"><span class="nm">' + esc(s.stage) + "</span>" + bar(p, true) + '<span class="pc">' + p + "%</span></div>"; }).join("") + '<div class="hint">Completion is the ' + (w ? "working-day weighted" : "simple") + " average of each task's percentage across " + k.total + " tasks; stage bars use the same method on that stage's tasks.</div></section>";
      h += '<section class="sec" aria-label="Design advice summary"><div class="sh"><h2>Design advice summary</h2></div>' + (Rp.advice.map(function (a) { var i = a.body.indexOf(": "); return '<div class="sm13"><b>' + esc(i > 0 ? a.body.slice(0, i) : "Advice") + ":</b> " + esc(i > 0 ? a.body.slice(i + 2) : a.body) + (a.task_id ? " (" + esc(a.task_id) + ")" : "") + (a.request_id ? " (" + esc(a.request_id) + ")" : "") + (a.approved ? " " + chip("Adopted", "green") : "") + "</div>"; }).join("") || '<div class="hint">No advice.</div>') + "</section>";
      h += '<section class="sec" aria-label="Recent changes"><div class="sh"><h2>Recent changes</h2></div>' + (D.events.length ? '<div class="scrollx"><table>' + D.events.map(function (e) { return '<tr><td class="small">' + esc(e.at) + '</td><td class="mono">' + esc(e.entity) + '</td><td class="small">' + esc(e.note || e.kind) + '</td><td class="small">' + esc(e.who) + "</td></tr>"; }).join("") + "</table></div>" : '<div class="hint">No changes yet.</div>') + "</section>";
      return h;
    },
    right: function () {
      var Rp = D.report, h = '<div class="rt-h">Risks and blockers</div>' + (Rp.risks.map(function (r) { return '<div class="riskc"><b>' + esc(r.title) + "</b>" + esc(r.detail) + "</div>"; }).join("") || '<div class="hint">None.</div>');
      if (P.showRem) h += '<div class="rt-h">Other reminders (not counted as risks)</div>' + (Rp.reminders.map(function (r) { return '<div class="inner sm13">' + esc(r.text) + "</div>"; }).join("") || '<div class="hint">None.</div>');
      return h + '<div class="rt-h">Next steps</div><ol class="stepl">' + Rp.next.map(function (n) { return "<li>" + esc(n) + "</li>"; }).join("") + "</ol>";
    }
  };


  var PG = { req: REQ, main: BOARD, timeline: TIMELINE, features: FEATURES, arch: ARCH, report: REPORT };
  var NAVBADGE = function () { return { main: D.tasks.filter(function (t) { return t.approval === "pending"; }).length, features: F.blocked.length, arch: pendInfra().length, report: D.report.kpi.risks }; };

  // ---------- shell ----------
  function focusOn() { return P.left === "rail" && P.right === "closed"; }
  function headerHtml() {
    var n = B.count(), full = P.left === "full", open = P.right === "open";
    return '<button class="btn hd" aria-expanded="' + full + '" aria-controls="left" ' + A("togLeft") + ">" + icon(full ? ARROW_L : ARROW_R, 2, "ico18") + (full ? "Collapse options" : "Expand options") + "</button>" +
      '<span class="name">' + esc(FM.header_prefix || "Project Management") + "</span>" + (PIDS.length ? '<label class="row sm13">Project <select id="pm-project">' + PIDS.map(function (i) { return '<option value="' + esc(i) + '"' + (i === PID ? " selected" : "") + ">" + esc(ALL.projects[i].project) + "</option>"; }).join("") + "</select></label>" : '<span class="name">' + esc(D.project) + "</span>") + (D.sample ? chip("Sample data") : "") + '<span class="sp"></span><span class="meta">rev ' + D.rev + " · " + esc(D.generated_at.slice(5, 16).replace("-", "/")) + " · read-only snapshot</span>" +
      (PERSIST ? "" : '<span class="nosave" role="status">Not saved this session</span>') +
      (route() === "req" || !n ? "" : '<span class="meta bsync" data-sync="short" role="status"></span>') +
      (route() === "req" ? "" : '<button class="btn hd" aria-expanded="' + S.drawer + '" aria-controls="drawer" ' + A("drawer") + ">Basket" + (n ? ' <span class="badge" aria-label="' + n + ' changes">' + n + "</span>" : "") + "</button>") +
      '<button class="btn hd' + (focusOn() ? " on" : "") + '" aria-pressed="' + focusOn() + '" ' + A("focus") + ">Focus mode</button>" +
      '<button class="btn hd" aria-expanded="' + open + '" aria-controls="right" ' + A("togRight") + ">" + (open ? "Hide details" : "Show details") + icon(open ? ARROW_R : ARROW_L, 2, "ico18") + "</button>";
  }
  function navHtml(r) {
    var bd = NAVBADGE();
    return '<nav class="nav" aria-label="Pages"><div class="nav-h">Pages</div>' + PAGES.map(function (p) {
      return '<a href="#' + p[0] + '"' + (p[0] === r ? ' aria-current="page"' : "") + (P.left === "rail" ? ' title="' + p[1] + '" aria-label="' + p[1] + '"' : "") + ">" + icon(ICON[p[0]]) + '<span class="navtxt">' + p[1] + "</span>" + (bd[p[0]] && P.left === "full" ? ' <span class="chip chip-terra" style="margin-left:auto">' + bd[p[0]] + "</span>" : "") + "</a>";
    }).join("") + "</nav>";
  }
  // ---------- where the basket is stored: painted in place, so a field being typed in is never rebuilt ----------
  function syncText(short) {
    var s = B.sync.state, t = B.sync.at, hm = t ? ("0" + t.getHours()).slice(-2) + ":" + ("0" + t.getMinutes()).slice(-2) : "";
    if (short) return { saved: "Saved to database", saving: "Saving", connecting: "Connecting", local: "Only in this browser" }[s];
    if (s === "saved") return B.count() ? "Saved to the database at " + hm + '. Ask Claude to "read the basket": it lists the changes first and applies them only after you agree.' : "Connected to the database. Changes are saved there by themselves.";
    if (s === "saving") return "Saving to the database.";
    if (s === "connecting") return "Connecting to the database. Changes are kept in this browser until then.";
    return "Only in this browser, not in the database. Claude cannot read it from here; use Copy for Cowork.";
  }
  function paintSync() {
    var els = document.querySelectorAll("[data-sync]"), s = B.sync.state, i, long;
    for (i = 0; i < els.length; i++) {
      long = els[i].getAttribute("data-sync") === "long";
      els[i].textContent = syncText(!long); els[i].setAttribute("data-state", s);
      if (long) els[i].className = s === "saved" ? "okbar" : s === "local" ? "warnbar" : "infobar";
    }
  }
  // a basket that arrives from another device waits while something is being typed, dragged or filled in
  function busy() { var a = document.activeElement; return !!(S.drag || $over.querySelector(".modal") || (a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName))); }
  function late() { setTimeout(function () { if (S.stale && !busy()) draw(); }, 0); }
  function draw() {
    S.stale = false;
    var r = route(), pg = PG[r], sc = [$left.scrollTop, $center.scrollTop, $right.scrollTop], act = document.activeElement, fid = act && act.getAttribute && act.getAttribute("data-act") ? act.getAttribute("data-act") + "|" + (act.getAttribute("data-p") || "") : null, was = act && act.id;
    var hd = pg.head();
    $top.innerHTML = headerHtml();
    $left.className = "left" + (P.left === "rail" ? " rail" : "");
    var lf = pg.left();
    $left.innerHTML = navHtml(r) + (P.left === "full" && lf ? '<div class="settings"><div class="set-h" style="margin:0">View settings</div>' + lf + "</div>" : "");
    $center.innerHTML = stepperHtml() + '<div class="head"><div class="t"><h1>' + esc(hd.title) + '</h1><p class="sub">' + esc(hd.sub) + '</p></div><div class="act">' + (hd.act || "") + "</div></div>" + pg.center();
    $right.className = "right" + (P.right === "open" ? "" : " closed");
    $right.innerHTML = P.right === "open" ? pg.right() + (r === "req" ? '<div class="rt-note">This page only shows data. Every step is driven from the chat; Claude writes to the database and rebuilds this view.</div>' : '<div class="rt-note">This page only shows data. Buttons that change data just add to the basket; ask Claude to read the basket, or paste it, to apply it.</div>') : "";
    $left.scrollTop = sc[0]; $center.scrollTop = sc[1]; $right.scrollTop = sc[2];
    if (fid) { var els = document.querySelectorAll("[data-act]"); for (var i = 0; i < els.length; i++) if (els[i].getAttribute("data-act") + "|" + (els[i].getAttribute("data-p") || "") === fid) { els[i].focus(); break; } }
    else if (was) { var e2 = document.getElementById(was); if (e2) e2.focus(); }
    document.title = hd.title + " · " + (FM.header_prefix || "Project Management") + ": " + D.project;
    if (S.scrollTo && r === "req") { var bx = document.getElementById("fbox-" + S.scrollTo); if (bx) { $center.scrollTop += bx.getBoundingClientRect().top - $center.getBoundingClientRect().top - ($center.querySelector(".fstep") ? $center.querySelector(".fstep").offsetHeight + 24 : 24); } S.scrollTo = 0; }
    drawDrawer();
  }
  function drawDrawer() {
    if (!S.drawer) { $drawer.style.display = "none"; $drawer.innerHTML = ""; paintSync(); return; }
    $drawer.style.display = "flex";
    var ops = B.ops(), txt = ops.length ? B.prompt() : "";
    $drawer.innerHTML = '<header><h2>Change basket</h2>' + chip(ops.length + " changes") + (ops.length ? chip("~" + Math.ceil(txt.length / 1024) + " KB") : "") + '<span class="sp"></span><button class="btn sm" ' + A("drawer") + ' aria-label="Close the basket">✕</button></header><div class="dbody">' +
      '<div data-sync="long" role="status"></div>' +
      (B.swept ? '<div class="okbar">' + (ops.length ? "The previous batch was already applied; these changes were made after it" : "The previous batch was already applied, so the basket was emptied") + "</div>" : "") +
(ops.length > 0 && txt.length > 20480 ? '<div class="warnbar">Over 20 KB: consider sending two smaller batches.</div>' : "") +
      (ops.length ? ops.map(function (o, i) { return '<div class="li"><div style="flex:1"><div class="sm13">' + esc(o._label || o.op) + '</div><div class="mono small mute">' + esc(o.op) + '</div></div><button class="btn sm" ' + A("rmop", i) + ' aria-label="Remove this change">✕</button></div>'; }).join("") : '<div class="empty">Empty. Buttons on the page add their changes here first.</div>') +
      (ops.length ? '<label class="fld">Note<input type="text" id="bnote" value="' + esc(B.state.note) + '"></label><label class="fld">On conflict (the database changed since this snapshot)<select id="bconf"><option value="skip"' + (B.state.on_conflict === "skip" ? " selected" : "") + ">Skip that change and report it (recommended)</option><option value=\"warn\"" + (B.state.on_conflict === "warn" ? " selected" : "") + ">Apply anyway with a warning</option><option value=\"abort\"" + (B.state.on_conflict === "abort" ? " selected" : "") + ">Abort the whole batch</option></select></label><label class=\"fld\">Text to paste into Cowork (or select all and copy)<textarea id=\"bout\" readonly style=\"min-height:150px\" class=\"mono\">" + esc(txt) + "</textarea></label>" : "") + "</div>" +
      (ops.length ? "<footer><button class=\"btn pri\" " + A("copyprompt") + ">Copy for Cowork</button><button class=\"btn\" " + A("copyjson") + ">Copy JSON only</button><button class=\"btn\" " + A("clearb") + ">Clear</button></footer>" : "") +
      '<div class="hint" style="padding:0 16px 12px">This page is a read-only snapshot (rev ' + D.rev + "). After applying, ask Claude to rebuild the view.</div>";
    var ta = $drawer.querySelector("#bout"); if (ta) ta.addEventListener("focus", function () { ta.select(); });
    paintSync();
  }

  // ---------- events ----------
  function selectItem(page, id, extra) { S.sel[page] = id; if (P.right !== "open") setP("right", "open"); if (extra) extra(); }
  function doCopy(t) { B.copy(t, function (ok) { if (ok) toast("Copied"); else { toast("Could not copy automatically; select the text and copy it"); S.drawer = true; draw(); var ta = document.getElementById("bout"); if (ta) { ta.value = t; ta.focus(); ta.select(); } } }); }
  function featOptions(skip) { return F.nodes.filter(function (f) { return f.id !== skip; }).map(function (f) { return { v: f.id, l: f.id + " " + f.title }; }); }
  var ACT = {
    // shell
    togLeft: function () { setP("left", P.left === "full" ? "rail" : "full"); },
    togRight: function () { setP("right", P.right === "open" ? "closed" : "open"); },
    focus: function () { if (focusOn()) { setP("left", "full"); setP("right", "open"); } else { setP("left", "rail"); setP("right", "closed"); } },
    drawer: function () { S.drawer = !S.drawer; },
    // board / timeline
    setStage: function (p, el) { setP("stage", el.value); }, setOwner: function (p, el) { setP("owner", el.value); }, setGroup: function (p) { setP("group", p); },
    togPct: function () { setP("showPct", !P.showPct); }, togSpec: function () { setP("showSpec", !P.showSpec); },
    setRange: function (p, el) { setP("tlRange", el.value); }, togPrereq: function () { setP("tlPrereq", !P.tlPrereq); }, togMine: function () { setP("tlMine", !P.tlMine); },
    setShift: function (p) { S.shift = p; },
    selTask: function (p) { selectItem(p[0], p[1]); },
    taskedit: function (p) { taskModal(p); }, newtask: newTaskModal,
    moveTask: function (p, el) { var v = el.value, t = task(p[0]); if (p[1] === "status" && v === "done" && t.approval === "pending") return toast(p[0] + " is waiting for approval; approve it first"); setTaskField(p[0], p[1], v, p[0] + " → " + (p[1] === "status" ? STATUS[v] : v)); },
    approve: function (p) { setTaskField(p, "approval", "approved", "Approve " + p); },
    addop: function (p) { add(p[0], p[1]); },
    // feature map
    setFmView: function (p) { setP("fmView", p); }, setFmStatus: function (p, el) { setP("fmStatus", el.value); }, togFmDone: function () { setP("fmHideDone", !P.fmHideDone); },
    selFeat: function (p) { setP("protoSel", ""); selectItem("features", p); }, setProtoSel: function (p, el) { setP("protoSel", el && el.value !== undefined && el.tagName === "SELECT" ? el.value : p); },
    setFeatStatus: function (p, el) { var f = feat(p); if (el.value === f.status) return; add({ op: "feature.set", id: p, status: el.value, expect: { status: f.status } }, p + " status " + f.status + " → " + el.value); },
    addfeat: function () { form("New feature", [{ k: "title", label: "Title" }, { k: "summary", label: "What it does", type: "textarea" }, { k: "parent", label: "Parent feature (optional)", type: "select", options: [{ v: "", l: "(top level)" }].concat(featOptions()) }], function (v) { if (!v.title) { toast("Please enter a title"); return false; } var o = { op: "feature.add", title: v.title }; if (v.summary) o.summary = v.summary; if (v.parent) o.parent = v.parent; add(o, "New feature " + v.title); }); },
    addSub: function (p) { form("New sub-feature of " + p, [{ k: "title", label: "Title" }, { k: "summary", label: "What it does", type: "textarea" }], function (v) { if (!v.title) { toast("Please enter a title"); return false; } var o = { op: "feature.add", title: v.title, parent: p }; if (v.summary) o.summary = v.summary; add(o, "New sub-feature " + v.title + " under " + p); }); },
    addDep: function (p) { form(p + " needs…", [{ k: "after", label: "Build this first", type: "select", options: featOptions(p) }], function (v) { add({ op: "feature.dep.add", feature: p, after: v.after }, p + " needs " + v.after); }); },
    unlinkDep: function (p) { add({ op: "feature.dep.remove", feature: p[0], after: p[1] }, p[0] + " no longer needs " + p[1]); },
    linkTask: function (p) { var f = feat(p); form("Link a task to " + p, [{ k: "task", label: "Task", type: "select", options: D.tasks.filter(function (t) { return f.own_tasks.indexOf(t.id) < 0; }).map(function (t) { return { v: t.id, l: t.id + " " + t.title }; }) }], function (v) { if (!v.task) return false; add({ op: "feature.tasks", id: p, add: [v.task] }, "Link " + v.task + " to " + p); }); },
    unlinkTask: function (p) { add({ op: "feature.tasks", id: p[0], remove: [p[1]] }, "Unlink " + p[1] + " from " + p[0]); },
    featRemove: function (p) { add({ op: "feature.remove", id: p, confirm: true }, "Delete feature " + p); },
    expandall: function () { var ed = D.expand_draft; ed.steps.forEach(function (st) { var o = { op: "task.add", title: st.title, stage: st.stage, spec_id: ed.spec, note: "Estimated " + st.workdays + " working days" }; if (ed.parent_task) o.parent_id = ed.parent_task; B.addOp(o, "New task: " + st.title); }); toast(ed.steps.length + " tasks added to the basket"); },
    // requirement clarification
    gostep: function (p) { S.scrollTo = p; S.fsel = p; },
    selstep: function (p) { selectItem("req", p, function () { S.fsel = p; }); },
    setReq: function (p, el) { setP("req", el.value); S.fsel = 0; },
    // architecture
    archnode: function (p) { S.archNode = S.archNode === p ? null : p; if (S.archNode && P.right !== "open") setP("right", "open"); },
    diff: function (p) { S.diff = p; if (p && P.right !== "open") setP("right", "open"); },
    pickAsset: function (p) { var a = byId(AR.assets, p[0]); if (p[1] === "reference") add({ op: "asset.select", id: p[0], kind: "reference", selected: !p[2] }, (p[2] ? "Turn off " : "Turn on ") + a.name); else if (!p[2]) add({ op: "asset.select", id: p[0], kind: p[1] }, "Use /" + a.name + " as the " + (p[1] === "drawing_skill" ? "drawing" : "system-design") + " skill"); },
    designArch: function () { var ds = AR.design_skills.filter(assetSelected)[0], dr = AR.drawing_skills.filter(assetSelected)[0]; add({ op: "arch.design" }, "Ask the agent to design the architecture with /" + (ds ? ds.name : "plan-system-design") + " and draw it with /" + (dr ? dr.name : "diagram-design")); },
    infrasync: function () { form("Sync the infra catalog", [{ k: "file", label: "Catalog file path", value: "arch/reference/infra-catalog-next.json" }], function (v) { add({ op: "infra.sync", file: v.file }, "Sync " + v.file); }); },
    // report
    setAlgo: function (p) { setP("algo", p); }, togRem: function () { setP("showRem", !P.showRem); },
    // basket
    rmop: function (p) { B.removeAt(p); }, clearb: function () { B.clear(); },
    copyprompt: function () { doCopy(B.prompt()); }, copyjson: function () { doCopy(B.json()); }
  };
  function run(el) { var f = ACT[el.getAttribute("data-act")], p = el.getAttribute("data-p"); if (!f) return; f(p ? JSON.parse(p) : undefined, el); if (!$over.querySelector(".modal")) draw(); }
  on(document, "click", function (e) {
    var row = e.target.closest && e.target.closest(".trow[data-row]");
    var el = e.target; while (el && el !== document && !(el.getAttribute && el.getAttribute("data-act"))) el = el.parentNode;
    if (el && el !== document) { if (el.tagName === "SELECT" || (el.tagName === "INPUT" && el.type !== "button") || el.disabled) return; return run(el); }
    if (row && !(e.target.closest && e.target.closest("a"))) { selectItem("timeline", row.getAttribute("data-row")); draw(); }
  });
  on(document, "keydown", function (e) {
    var t = e.target;
    if ((e.key === "Enter" || e.key === " ") && t.getAttribute && t.getAttribute("role") === "button" && t.tagName === "DIV" && t.getAttribute("data-act")) { e.preventDefault(); run(t); return; }
    if (e.key === "Escape" && S.drawer && !$over.firstChild) { S.drawer = false; draw(); }
  });
  on(document, "change", function (e) {
    var el = e.target;
    if (el.id === "pm-project") return switchProject(el.value);
    if (el.id === "bnote") return B.setNote(el.value);
    if (el.id === "bconf") return B.setConflict(el.value);
    if (el.getAttribute("data-note")) { NOTES[el.getAttribute("data-note")] = el.value; if (!el.value) delete NOTES[el.getAttribute("data-note")]; save("notes", NOTES); return; }
    var bind = el.getAttribute("data-bind");
    if (bind) { setBind(bind, el.type === "checkbox" ? el.checked : el.value); if (el.tagName === "SELECT" || el.type === "checkbox") draw(); return; }
    if ((el.tagName === "SELECT" || el.tagName === "INPUT") && el.getAttribute("data-act")) run(el);
  });
  on(document, "input", function (e) {
    var el = e.target, bind = el.getAttribute && el.getAttribute("data-bind");
    if (bind && el.type !== "checkbox" && el.tagName !== "SELECT") setBind(bind, el.value);
  });
  function setBind(path, v) { var p = path.split("."), o = S; for (var i = 0; i < p.length - 1; i++) o = o[p[i]]; o[p[p.length - 1]] = v; }

  // ---------- board drag and drop (adds changes to the basket only) ----------
  function colOf(t) { while (t && t !== document && !(t.getAttribute && t.getAttribute("data-col"))) t = t.parentNode; return t && t !== document ? t : null; }
  function clearOver() { var o = document.querySelectorAll(".bcol.over"); for (var i = 0; i < o.length; i++) o[i].classList.remove("over"); }
  on(document, "dragstart", function (e) {
    var c = e.target.closest && e.target.closest(".kcard[data-card]"); if (!c) return;
    S.drag = c.getAttribute("data-card"); c.classList.add("dragging");
    try { e.dataTransfer.setData("text/plain", S.drag); e.dataTransfer.effectAllowed = "move"; } catch (x) { /* ignore */ }
  });
  on(document, "dragover", function (e) { var c = colOf(e.target); if (!c || !S.drag) return; e.preventDefault(); try { e.dataTransfer.dropEffect = "move"; } catch (x) { /* ignore */ } if (!c.classList.contains("over")) { clearOver(); c.classList.add("over"); } });
  on(document, "dragleave", function (e) { var c = colOf(e.target); if (c && !c.contains(e.relatedTarget)) c.classList.remove("over"); });
  on(document, "dragend", function () { S.drag = null; clearOver(); var d = document.querySelectorAll(".kcard.dragging"); for (var i = 0; i < d.length; i++) d[i].classList.remove("dragging"); });
  on(document, "drop", function (e) {
    var c = colOf(e.target); if (!c || !S.drag) return;
    e.preventDefault(); var id = S.drag, key = c.getAttribute("data-col"), field = P.group === "stage" ? "stage" : "status", t = task(id); S.drag = null; clearOver();
    if (!t) return;
    if (eff(t)[field] === key) return draw();
    if (field === "status" && key === "done" && t.approval === "pending") { toast(id + " is waiting for approval; approve it first"); return draw(); }
    setTaskField(id, field, key, id + " → " + (field === "status" ? STATUS[key] : key));
    S.sel.main = id; draw();
  });

  B.on(function (what) {
    if (what === "sync") return paintSync();
    if (what === "remote" && busy()) { S.stale = true; return; }
    if (!$over.querySelector(".modal")) draw();
  });
  on(document, "focusout", late); on(document, "dragend", late);
  function flushAll() { for (var k in BASKETS) BASKETS[k].flush(); }
  on(document, "visibilitychange", function () { if (document.visibilityState === "hidden") flushAll(); });
  on(window, "pagehide", flushAll);
  on(window, "hashchange", function () { setP("page", route()); draw(); window.scrollTo(0, 0); $center.scrollTop = 0; });
  draw();
  B.connect();
  }
  boot();
})();
