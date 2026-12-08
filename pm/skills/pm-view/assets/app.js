/* app.js - the 7-page read-only view (warm-paper Ivory, three-column shell). Data comes from the embedded #pm-data.
 * Every button that changes data only puts an op into the change basket (basket.js), drag-and-drop on the board included.
 * "How to look" settings (side panels, grouping, filters) are view prefs in localStorage and never produce ops. */
(function () {
  "use strict";
  var D = JSON.parse(document.getElementById("pm-data").textContent);
  var CFG = D.config || { layout: { left: "full", right: "open" } };
  var B = new window.PMBasket({ project: D.project, db_name: D.db_name, rev: D.rev, applied_batches: D.applied_batches });
  var ST = window.PMBasket.store, PERSIST = window.PMBasket.persistent;
  var $top = document.getElementById("top"), $left = document.getElementById("left"), $center = document.getElementById("center"), $right = document.getElementById("right");
  var $over = document.getElementById("over"), $drawer = document.getElementById("drawer");
  var F = D.features, R = D.requests, AR = D.arch;

  // ---------- small helpers ----------
  var STATUS = { backlog: "Backlog", todo: "To do", doing: "Doing", review: "Review", done: "Done" }, SORDER = ["backlog", "todo", "doing", "review", "done"];
  var STAGES = ["Requirements", "Design", "Build", "Refactor", "Test", "Verify"];
  var STAGE_CHIP = { Requirements: "blue", Design: "amber", Build: "green", Test: "purple", Verify: "gray", Refactor: "pink" };
  var FEAT_STATUS = ["todo", "draft", "doing", "review", "done"], FST_LABEL = { todo: "Not started", draft: "Draft", doing: "Doing", review: "Review", done: "Done" };
  var REQ_STEPS = ["intake", "clarifying", "spec", "review", "done"];
  var REQ_LABEL = { intake: "Intake", clarifying: "Clarify", spec: "Spec & design", review: "Review", done: "Done", abandoned: "Abandoned" };
  var ICON = { request: "M4 5h16v11H9l-5 4z", main: "M4 5h4v14H4zM10 5h4v9h-4zM16 5h4v12h-4z", timeline: "M4 6h10M8 12h12M6 18h9",
    features: "M3 10h6v4H3zM15 4h6v4h-6zM15 16h6v4h-6zM9 12h3l3-6M12 12l3 6", arch: "M12 3l9 5-9 5-9-5zM3 13l9 5 9-5", handoff: "M4 8h14l-3-3M20 16H6l3 3", report: "M5 20V10M12 20V4M19 20v-7" };
  var PAGES = [["request", "Request & Design"], ["main", "Board"], ["timeline", "Timeline"], ["features", "Feature Map"], ["arch", "Architecture"], ["handoff", "Handoff"], ["report", "Report"]];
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
  function isPend(id) { return B.ops().some(function (o) { return o.id === id || o.task === id || o.feature === id || o.request === id; }); }
  function pendMark(id) { return isPend(id) ? ' <span class="chip pendmark">pending</span>' : ""; }
  function bar(p, big) { return '<div class="bar' + (big ? " big" : "") + (p === 100 ? " ok" : "") + '"><i style="width:' + p + '%"></i></div>'; }
  // very small markdown renderer for spec text and reports (headings, bullets, `code`, paragraphs)
  function mdHtml(t) {
    var out = [], inList = false;
    function inl(s) { return esc(s).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>"); }
    String(t || "").split("\n").forEach(function (ln) {
      var m;
      if ((m = /^(#{1,4})\s+(.*)$/.exec(ln))) { if (inList) { out.push("</ul>"); inList = false; } out.push("<h" + (m[1].length + 2) + ' class="mdh">' + inl(m[2]) + "</h" + (m[1].length + 2) + ">"); }
      else if ((m = /^\s*[-*]\s+(.*)$/.exec(ln))) { if (!inList) { out.push("<ul>"); inList = true; } out.push("<li>" + inl(m[1]) + "</li>"); }
      else if (!ln.trim()) { if (inList) { out.push("</ul>"); inList = false; } }
      else { if (inList) { out.push("</ul>"); inList = false; } out.push("<p>" + inl(ln) + "</p>"); }
    });
    if (inList) out.push("</ul>");
    return '<div class="md">' + out.join("") + "</div>";
  }

  // ---------- prefs (how to look only: never in the db, never an op) ----------
  var KEYP = function (n) { return "pm:" + D.project + ":" + n; };
  function load(n, def) { try { var s = ST.get(KEYP(n)); if (s) return JSON.parse(s); } catch (e) { /* ignore */ } return def; }
  function save(n, v) { try { ST.set(KEYP(n), JSON.stringify(v)); } catch (e) { /* ignore */ } }
  var DEF = { page: "request", left: "full", right: "open", group: "status", stage: "all", owner: "all", showPct: true, showSpec: true,
    tlRange: "all", tlPrereq: true, tlMine: false, fmView: "map", fmStatus: "all", fmHideDone: false, hScn: "task", algo: "", showRem: false };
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
  var S = { sel: { main: firstPend.id, timeline: firstPend.id, features: (F.roots || [])[0], request: R.current || (R.list[0] && R.list[0].id) || null },
    shift: 3, archNode: null, diff: null, h: { to: (D.handoff.receivers[0] || {}).id || "", note: "", stack: false, preview: false }, sent: false, drawer: false, drag: null };
  function route() { var r = (location.hash || "").replace(/^#\/?/, ""); return PG[r] ? r : (PG[P.page] ? P.page : "request"); }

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
    var c = Object.assign({}, t); for (var k in o) if (k !== "op" && k !== "id" && k !== "expect" && k !== "_label") c[k] = o[k];
    if (o.status === "done" && o.pct === undefined) c.pct = 100;
    c._pend = true; return c;
  }
  function setTaskField(id, field, value, label) {                 // one field of a task: merges into the basket, and going back to the saved value removes it
    var t = task(id), L = B.ops(), op = null, i;
    for (i = 0; i < L.length; i++) if (L[i].op === "task.set" && L[i].id === id) { op = L[i]; break; }
    if (String(value == null ? "" : value) === String(t[field] == null ? "" : t[field])) {
      if (op && field in op) {
        delete op[field]; if (op.expect) delete op.expect[field];
        if (!Object.keys(op).some(function (k) { return k !== "op" && k !== "id" && k !== "expect" && k !== "_label"; })) L.splice(i, 1);
        B.save(); toast("Back to the saved value; removed from the basket");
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
      '<div class="small mute">Changes go into the basket only; nothing here is saved to the database.</div>' +
      '<div class="row sm13">Prerequisites: ' + (deps.length ? deps.map(function (d) { return chip(d) + '<button class="btn sm" data-rm="' + d + '" aria-label="Remove prerequisite ' + d + '">✕</button>'; }).join(" ") : "none") + "</div>" +
      '<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px 12px">' +
      fld("status", "Status", "select", o.status, SORDER.map(function (k) { return { v: k, l: STATUS[k] }; })) + fld("pct", "Progress %", "number", o.pct) +
      fld("stage", "Stage", "select", o.stage, STAGES) + fld("owner", "Owner", "text", o.owner || "") +
      fld("start_date", "Start", "date", o.start_date || "") + fld("end_date", "End", "date", o.end_date || "") +
      fld("approval", "Approval", "select", o.approval, ["none", "pending", "approved"]) + fld("title", "Title", "text", o.title) + "</div>" +
      '<div class="row" style="margin-top:8px"><button class="btn pri" data-m="save">Save changes</button><label class="sr-only" for="f_dep">Add prerequisite</label><select id="f_dep" data-sel="dep"><option value="">+ Prerequisite…</option>' + others.map(function (x) { return '<option value="' + x.id + '">' + x.id + " " + esc(x.title) + "</option>"; }).join("") + "</select></div>" +
      '<div class="row">Push back <input data-days aria-label="Working days" type="number" value="1" style="width:72px"> working days <button class="btn sm" data-m="shift">Push back (moves followers)</button><button class="btn sm" data-m="early">Pull forward</button><span class="sp"></span>' +
      (o.handoff_state === "pending" ? '<button class="btn sm" data-m="confirm">Confirm handoff</button>' : "") + '<button class="btn sm" data-m="remove">Delete</button></div></div></div>';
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
      if (m === "confirm") { add({ op: "handoff.confirm", id: id }, id + " handoff confirmed"); return closeModal(); }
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
    head: function () { var n = boardTasks().length; return { title: "Task board", sub: "Drag a card to another column to change its " + (P.group === "stage" ? "stage" : "status") + ". Nothing is saved until you send the basket to Cowork. Click a card for details.", act: '<span class="small mute">' + n + " cards · grouped by " + (P.group === "stage" ? "stage" : "status") + '</span><button class="btn pri" ' + A("newtask") + ">+ New task</button>" }; },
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
      h += '<div class="row">' + (t.approval === "pending" ? '<button class="btn pri" ' + A("approve", t.id) + ">Approve</button>" : "") + '<a class="btn" href="#handoff" ' + A("gohand", "task") + ">Hand off</a></div>";
    } else {
      var deps = (t.deps || []).join(", ") || "-";
      h += '<div class="kv"><div>Owner</div><div>' + esc(t.owner || "-") + "</div><div>Needs</div><div>" + esc(deps) + "</div><div>Start</div><div>" + md(t.start_date) + "</div><div>End</div><div>" + md(t.end_date) + "</div><div>Working days</div><div>" + t.workdays + "</div><div>Done</div><div>" + t.pct + "%</div></div>";
      var so = { op: "task.shift", id: t.id, days: S.shift, expect: { end_date: db.end_date } };
      h += '<div class="rt-h">Push back</div>' + segCtl("Days", "setShift", S.shift, [[-1, "-1 day"], [1, "+1 day"], [3, "+3 days"]]) +
        '<div class="row"><button class="btn pri" ' + A("addop", [so, t.id + (S.shift > 0 ? " pushed back " : " pulled forward ") + Math.abs(S.shift) + " working days"]) + '>Add to basket</button><a class="btn" href="#handoff" ' + A("gohand", "task") + ">Hand off</a></div>";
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
      var h = '<div class="scrollx"><div class="tl" role="table" aria-label="Task timeline"><div class="trow th" role="row"><div>ID</div><div>Task</div><div>Stage</div><div>Owner</div><div>Needs</div><div>Start</div><div>End</div><div>Days</div><div>Done</div><div>Handoff</div><div class="gcell"><div class="gscale">' + ticks + "</div></div></div>";
      h += rows.map(function (t) {
        var s = Math.max(w.a, dnum(t.start_date)), e = Math.min(w.b, dnum(t.end_date)), done = t.pct === 100;
        return '<div class="trow" role="row" aria-selected="' + (S.sel.timeline === t.id) + '" data-row="' + t.id + '"><div class="mono">' + t.id + (CH[t.id] ? '<span class="newdot"></span>' : "") + '</div><div><button class="rowbtn" aria-pressed="' + (S.sel.timeline === t.id) + '" ' + A("selTask", ["timeline", t.id]) + ">" + esc(t.title) + "</button></div><div>" + chip(t.stage, STAGE_CHIP[t.stage]) + "</div><div>" + esc(t.owner || "-") + "</div><div>" + esc((t.deps || []).join(", ") || "-") + "</div><div>" + md(t.start_date) + "</div><div>" + md(t.end_date) + "</div><div>" + t.workdays + "</div><div>" + t.pct + '%</div><div class="hoc"><a href="#handoff" ' + A("gohand", "task") + ">Hand off</a></div>" +
          '<div class="gcell" style="background:' + grid + '">' + '<div class="gb' + (done ? " done" : "") + (pre.indexOf(t.id) >= 0 ? " pre" : "") + '" style="left:' + pc(s).toFixed(3) + "%;width:" + ((e - s + 1) / N * 100).toFixed(3) + '%"><i style="width:' + t.pct + '%"></i></div>' +
          (w.today >= w.a && w.today <= w.b ? '<div class="today" style="left:' + pc(w.today).toFixed(3) + '%"></div>' : "") + "</div></div>";
      }).join("") + "</div></div>";
      return h + '<p class="hint">The table comes from the start date, end date and prerequisite fields in the database; the bars are computed, never drawn by hand. "Hand off" on a row packs that task, its prerequisites and its schedule for someone else.</p>';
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
  var FEATURES = {
    head: function () { return { title: "Feature Map", sub: "Start from what the product does. Features nest under their parent, a dependency means \"build this first\", and progress rolls up from the tasks linked to each feature.", act: '<span class="small mute">' + F.nodes.length + " features · " + F.blocked.length + ' blocked</span><button class="btn pri" ' + A("addfeat") + ">+ New feature</button>" }; },
    left: function () { return segCtl("View", "setFmView", P.fmView, [["map", "Map"], ["layers", "Build order"]]) + selectCtl("Status", "setFmStatus", P.fmStatus, [["all", "All"]].concat(FEAT_STATUS.map(function (s) { return [s, FST_LABEL[s]]; }))) + switchCtl("Hide finished features", "togFmDone", P.fmHideDone); },
    center: function () {
      if (!F.nodes.length) return '<section class="sec"><div class="empty">No features yet. Start a request in Request &amp; Design; accepted proposals become features.</div></section>';
      var h;
      if (P.fmView === "layers") {
        h = '<div class="board">' + F.layers.map(function (ids, i) {
          var L = ids.map(feat).filter(function (f) { return f && featVisible(f) && (P.fmStatus === "all" || f.status === P.fmStatus) && !(P.fmHideDone && f.status === "done"); });
          return '<section class="bcol fcol" aria-label="Layer ' + i + '"><div class="ch">' + (i === 0 ? "Build first" : "Layer " + i) + '<span class="n">' + L.length + "</span></div>" + (L.map(fcard).join("") || '<div class="small mute dropnote">Nothing here</div>') + "</section>";
        }).join("") + "</div>" + '<p class="hint">Columns are the build order: a feature sits one layer after the last feature it needs.</p>';
      } else {
        h = '<div class="fmap">' + F.roots.map(fnode).join("") + "</div>" + '<p class="hint">Nesting = parent and sub-feature. "needs F1-1" = build F1-1 first. A feature is blocked while a feature it needs is not done.</p>';
      }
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
      h += '<div class="rt-h">Needs (build first)</div>' + (f.deps.length ? f.deps.map(function (d) { var x = feat(d); return '<div class="li"><a href="#features" ' + A("selFeat", d) + ">" + esc(d) + "</a><span class=\"sm13\" style=\"flex:1\">" + esc(x ? x.title : "") + '</span><button class="btn sm" ' + A("unlinkDep", [f.id, d]) + ' aria-label="Remove dependency on ' + esc(d) + '">✕</button></div>'; }).join("") : '<div class="hint">Nothing.</div>');
      h += '<div class="rt-h">Needed by</div>' + (f.needed_by.length ? f.needed_by.map(function (d) { var x = feat(d); return '<div class="li"><a href="#features" ' + A("selFeat", d) + ">" + esc(d) + "</a><span class=\"sm13\">" + esc(x ? x.title : "") + "</span></div>"; }).join("") : '<div class="hint">Nothing.</div>');
      h += '<div class="rt-h">Tasks (' + f.n_done + "/" + f.n_tasks + ' done)</div>' + (tl.length ? tl.map(function (t) { return '<div class="li"><a href="#main" ' + A("selTask", ["main", t.id]) + ">" + t.id + '</a><span class="sm13" style="flex:1">' + esc(t.title) + "</span>" + stChip(t.status) + (f.own_tasks.indexOf(t.id) >= 0 ? '<button class="btn sm" ' + A("unlinkTask", [f.id, t.id]) + ' aria-label="Unlink ' + t.id + '">✕</button>' : "") + "</div>"; }).join("") : '<div class="hint">No tasks linked yet.</div>');
      if (kids.length) h += '<div class="rt-h">Sub-features</div>' + kids.map(function (k) { return '<div class="li"><a href="#features" ' + A("selFeat", k.id) + ">" + esc(k.id) + '</a><span class="sm13" style="flex:1">' + esc(k.title) + "</span>" + fChip(k.status) + "</div>"; }).join("");
      h += '<div class="rt-h">Actions</div><div class="row"><button class="btn sm" ' + A("addSub", f.id) + ">+ Sub-feature</button><button class=\"btn sm\" " + A("addDep", f.id) + ">+ Needs…</button><button class=\"btn sm\" " + A("linkTask", f.id) + ">Link task…</button></div>" +
        '<div class="row"><button class="btn sm" ' + A("featRequest", f.id) + '>Start a request for it</button><a class="btn sm" href="#handoff" ' + A("gohand", "feature") + ">Hand off</a><button class=\"btn sm\" " + A("featRemove", f.id) + ">Delete</button></div>";
      return h + noteBox(f.id);
    }
  };

  // ---------- page: Request & Design ----------
  function curReq() { return S.sel.request && R.detail[S.sel.request] ? R.detail[S.sel.request] : null; }
  function reqPrompt(kind, r) {
    var id = r ? r.id : null, sk = r ? r.skills : R.default_skills, where = id ? "request " + id : "a new request";
    var intro = "Use the pm-request skill (python pm/skills/pm-request/scripts/request.py) for " + where + ". ";
    if (kind === "urd") return intro + "I will paste a URD (user requirement document) below the line. Save it unchanged as a backup source (kind urd), then start /" + sk.clarify + " to clarify it: ask me ONE question at a time, record each answer, and keep the open items. When the questions are done, write the spec (spec.md) with a Traceability block pointing to the URD and the Q&A, then rebuild the view and republish the artifact.\n\n--- paste the URD below this line ---\n";
    if (kind === "chat") return intro + "I will paste a conversation below the line. Save it unchanged as a backup source (kind conversation), then start /" + sk.clarify + " to clarify what is still unclear: ONE question at a time, recorded answer by answer. When done, write the spec (spec.md) with a Traceability block pointing to the conversation and the Q&A, then rebuild the view and republish the artifact.\n\n--- paste the conversation below this line ---\n";
    if (kind === "grill") return intro + "Continue /" + sk.clarify + " for " + id + ": read the sources and the answers so far, ask me the next question (one at a time), record my answer and update the open items. Republish the artifact when we stop.";
    if (kind === "spec") return intro + "Write or update the spec for " + id + " (spec body with Requirements and Design sections, each line traced to its URD / conversation / question), save it with request.spec.set, then rebuild the view and republish the artifact.";
    return intro;
  }
  function stepper(r) {
    var i = REQ_STEPS.indexOf(r.status);
    return '<ol class="stepper" aria-label="Request progress">' + REQ_STEPS.map(function (s, k) { return '<li class="' + (k < i || r.status === "done" ? "done" : k === i ? "cur" : "") + '"' + (k === i ? ' aria-current="step"' : "") + "><span>" + (k + 1) + "</span>" + REQ_LABEL[s] + "</li>"; }).join("") + "</ol>" + (r.status === "abandoned" ? chip("Abandoned", "pink") : "");
  }
  function nextHint(r) {
    var h = { intake: "Next: copy a prompt below and paste your URD or conversation in the Cowork chat.", clarifying: "Next: answer the Grill-me questions in the Cowork chat. The agent records them and republishes this page.",
      spec: "Next: ask the agent to write the spec, then request a review.", review: "Next: go through the review findings (accept or reject), let the agent apply the accepted ones, then finish the request.", done: "This request is done. Its accepted features are on the Feature Map." };
    return h[r.status] || "";
  }
  function copyCard(title, sub, kind, id) { return '<div class="copycard"><div><b>' + esc(title) + '</b><div class="small mute">' + esc(sub) + '</div></div><button class="btn sm" ' + A("cpq", [kind, id]) + ">Copy prompt for Cowork</button></div>"; }
  function skillPick(r, role, label, options) {
    var cur = r.skills[role];
    return '<label class="fld">' + esc(label) + "<select " + A("setReqSkill", [r.id, role]) + ">" + options.map(function (n) { return '<option value="' + esc(n) + '"' + (n === cur ? " selected" : "") + ">/" + esc(n) + "</option>"; }).join("") + "</select></label>";
  }
  function skillOptions(role, cur) {
    var base = { clarify: ["grill-me"], review: ["elephant-goldfish-doc-reviewer"], design: AR.design_skills.map(function (a) { return a.name; }) }[role] || [];
    if (cur && base.indexOf(cur) < 0) base = base.concat([cur]);
    return base;
  }
  var REQUEST = {
    head: function () { return { title: "Request & Design", sub: "Turn a URD or a conversation into a clarified, reviewed spec. The Cowork chat does the talking; this page shows the result and keeps the backups.", act: '<button class="btn pri" ' + A("newreq") + ">+ New request</button>" }; },
    left: function () {
      return setH("Requests") + (R.list.length ? R.list.map(function (r) { return '<button class="btn' + (S.sel.request === r.id ? " on" : "") + '" style="justify-content:flex-start;width:100%;flex-wrap:wrap" aria-pressed="' + (S.sel.request === r.id) + '" ' + A("selReq", r.id) + "><span class=\"mono small\">" + esc(r.id) + "</span> " + esc(r.title) + " " + chip(REQ_LABEL[r.status] || r.status, r.status === "done" ? "green" : r.status === "review" ? "amber" : "gray") + (r.open_findings ? chip(r.open_findings + " open", "pink") : "") + "</button>"; }).join("") : '<div class="hint">No requests yet.</div>');
    },
    center: function () {
      var r = curReq(), h = "";
      if (!r) {
        return '<section class="sec"><div class="sh"><h2>Start a request</h2></div><div class="hint">A request starts from a URD (requirements document) or a conversation. Copy one of these prompts, paste it in the Cowork chat and add your text below the line. The agent backs it up, asks clarifying questions with /grill-me, writes the spec and republishes this page.</div>' +
          copyCard("From a URD", "Paste the requirements document in the chat", "urd", null) + copyCard("From a conversation", "Paste a chat or meeting notes in the chat", "chat", null) + '<div class="row"><button class="btn pri" ' + A("newreq") + ">+ New request (empty)</button></div></section>";
      }
      var open = r.items.filter(function (i) { return i.status === "active" && i.kind === "open"; }), qa = r.questions;
      h += '<section class="sec" aria-label="Request"><div class="sh"><h2><span class="mono small mute">' + esc(r.id) + "</span> " + esc(r.title) + "</h2>" + (r.feature ? chip("feature " + r.feature.id, "blue") : "") + pendMark(r.id) + "</div>" + stepper(r) + '<div class="hint">' + esc(nextHint(r)) + "</div></section>";
      // 1 sources
      h += '<section class="sec" aria-label="Sources"><div class="sh"><h2>1 · Sources (backup)</h2>' + chip(r.sources.length + " saved") + '</div><div class="small mute">Pasted in the Cowork chat. Each source is saved unchanged under specs/requests/' + esc(r.id) + "/backup/ and is cited from the spec.</div>" +
        (r.sources.map(function (s) { return '<div class="inner"><div class="row"><b class="mono">' + esc(s.label) + "</b><span class=\"sm13\" style=\"flex:1\">" + esc(s.title) + '</span><span class="mono small mute">' + esc(s.file) + " · " + esc((s.hash || "").slice(0, 8)) + '</span></div><div class="small mute pre1">' + esc((s.preview || "").replace(/\s+/g, " ")) + "…</div></div>"; }).join("") || '<div class="hint">No source yet.</div>') +
        copyCard("Add a URD", "Paste the requirements document in the Cowork chat", "urd", r.id) + copyCard("Add a conversation", "Paste a chat or notes in the Cowork chat", "chat", r.id) + "</section>";
      // 2 grill
      h += '<section class="sec" aria-label="Clarify"><div class="sh"><h2>2 · Clarify with /' + esc(r.skills.clarify) + "</h2>" + chip(r.questions.filter(function (q) { return q.status === "answered"; }).length + "/" + qa.length + " answered") + '</div><div class="small mute">One question at a time, in the Cowork chat. The Q&amp;A is backed up as backup/grill.md.</div>' +
        (qa.length ? qa.map(function (q) { return '<div class="qa"><div class="q"><span class="mono small mute">Q' + q.seq + "</span> " + esc(q.question) + (q.status === "open" ? " " + chip("open", "amber") : q.status === "skipped" ? " " + chip("skipped") : "") + "</div>" + (q.options && q.options.length ? '<div class="small mute">Options: ' + q.options.map(esc).join(" · ") + "</div>" : "") + (q.answer ? '<div class="a">' + esc(q.answer) + "</div>" : "") + "</div>"; }).join("") : '<div class="hint">No questions yet.</div>') +
        (open.length ? '<div class="rt-h">Open items</div>' + open.map(function (i) { return '<div class="li"><span class="sm13">' + esc(i.text) + "</span></div>"; }).join("") : "") +
        copyCard(qa.length ? "Continue the clarification" : "Start the clarification", "Runs /" + r.skills.clarify + " in the Cowork chat", "grill", r.id) + "</section>";
      // 3 spec & design
      var sp = r.spec, hasSpec = sp && sp.body && sp.body.trim();
      h += '<section class="sec" aria-label="Spec and design"><div class="sh"><h2>3 · Spec &amp; design</h2>' + (sp ? chip("v" + sp.version, "blue") + chip(sp.spec_status || "draft", "gray") : "") + (r.spec_path ? '<span class="mono small mute">' + esc(r.spec_path) + "</span>" : "") + "</div>" +
        '<div class="small mute">The agent writes spec.md. A Traceability block at the end points to the URD, the conversation and the questions used. Edit the spec by asking in the Cowork chat.</div>' +
        (hasSpec ? '<div class="specbox">' + mdHtml(sp.text) + "</div>" : '<div class="hint">No spec yet.</div>') +
        '<div class="row">' + '<button class="btn" ' + A("cpq", ["spec", r.id]) + ">Copy prompt: write the spec</button>" +
        '<button class="btn pri" ' + A("addop", [{ op: "request.design", request: r.id }, "Design " + r.id + " with /" + r.skills.design]) + (hasSpec ? "" : " disabled") + ">Design with /" + esc(r.skills.design) + "</button></div>" + "</section>";
      // 4 review
      h += '<section class="sec" aria-label="Review"><div class="sh"><h2>4 · Review with /' + esc(r.skills.review) + '</h2></div><div class="small mute">A fresh, read-only reviewer reads the spec and writes a review report with suggested changes. Accepted findings are applied by the agent.</div>' +
        '<div class="row"><button class="btn pri" ' + A("addop", [{ op: "request.review", request: r.id }, "Review " + r.id + " with /" + r.skills.review]) + (hasSpec ? "" : " disabled") + ">Review with /" + esc(r.skills.review) + "</button></div>";
      h += r.reviews.length ? r.reviews.slice().reverse().map(function (rv) {
        var vc = { approve: "green", revise: "amber", blocked: "pink" }[rv.verdict] || "gray";
        return '<div class="rev"><div class="row"><b class="sm13">Review #' + rv.id + "</b>" + (rv.status === "done" ? chip(rv.verdict || "done", vc) : chip("requested", "amber")) + (rv.stale ? chip("spec changed since", "terra") : "") + '<span class="sp"></span><span class="small mute">' + esc((rv.completed_at || rv.requested_at || "").slice(0, 16)) + "</span></div>" +
          (rv.summary ? '<div class="sm13">' + esc(rv.summary) + "</div>" : '<div class="hint">Waiting for the agent to run the review.</div>') +
          (rv.report ? '<details><summary class="small">Report' + (rv.report_path ? " · " + esc(rv.report_path) : "") + "</summary>" + mdHtml(rv.report) + "</details>" : "") +
          (rv.findings || []).map(function (f) {
            var st = findingStatus(f);
            return '<div class="finding"><div class="row">' + chip(f.severity, { blocker: "pink", major: "pink", minor: "amber", nit: "gray" }[f.severity] || "gray") + '<span class="small mute">' + esc(f.section || "") + "</span>" + chip(st, { accepted: "green", fixed: "green", rejected: "gray", open: "amber" }[st] || "gray") + '</div><div class="sm13">' + esc(f.finding) + '</div><div class="small"><b>Suggested change:</b> ' + esc(f.suggestion || "-") + '</div><div class="row"><button class="btn sm" ' + A("finding", [f.id, "accepted"]) + (st === "accepted" || st === "fixed" ? " disabled" : "") + ">Accept</button><button class=\"btn sm\" " + A("finding", [f.id, "rejected"]) + (st === "rejected" ? " disabled" : "") + ">Reject</button></div></div>";
          }).join("") + "</div>";
      }).join("") : '<div class="hint">No review yet.</div>';
      h += "</section>";
      // 5 proposals
      h += '<section class="sec" aria-label="Features"><div class="sh"><h2>5 · Features for the Feature Map</h2>' + chip(r.proposals.filter(function (p) { return p.status === "accepted"; }).length + " accepted") + '</div><div class="small mute">The agent proposes features while writing the spec. Accept the ones you want, then finish the request: accepted proposals are added to the Feature Map.</div>' +
        (r.proposals.length ? r.proposals.map(function (p) { return '<div class="li"><div style="flex:1"><b class="mono sm13">' + esc(p.temp_id) + "</b> " + esc(p.title) + '<div class="small mute">' + esc(p.summary || "") + " · under " + esc(p.parent_id || "top level") + ((p.depends_on || []).length ? " · needs " + p.depends_on.map(esc).join(", ") : "") + "</div></div>" + chip(p.status, { accepted: "green", rejected: "gray" }[p.status] || "amber") + '<button class="btn sm" ' + A("proposal", [r.id, p.temp_id, "accept"]) + (p.status === "accepted" ? " disabled" : "") + ">Accept</button><button class=\"btn sm\" " + A("proposal", [r.id, p.temp_id, "reject"]) + (p.status === "rejected" ? " disabled" : "") + ">Reject</button></div>"; }).join("") : '<div class="hint">No proposals yet.</div>') +
        '<div class="row"><button class="btn pri" ' + A("addop", [{ op: "request.finish", request: r.id }, "Finish " + r.id]) + (r.status === "done" ? " disabled" : "") + ">Finish request</button></div></section>";
      // 6 tasks
      var ed = D.expand_draft;
      h += '<section class="sec" aria-label="Tasks"><div class="sh"><h2>6 · Expand into tasks</h2></div><div class="small mute">After the spec is settled, the agent can break it into tasks. Review the draft, then add the tasks to the basket.</div>' +
        '<div class="row"><button class="btn" ' + A("addop", [{ op: "spec.expand", spec: r.id }, "Ask the agent to expand " + r.id + " into tasks"]) + (hasSpec ? "" : " disabled") + ">Ask agent to expand " + esc(r.id) + "</button></div>" +
        (ed && ed.steps ? '<div class="rt-h">Draft for ' + esc(ed.spec) + "</div>" + ed.steps.map(function (st) { return '<div class="li"><span class="sm13" style="flex:1">' + esc(st.title) + "</span>" + chip(st.stage, STAGE_CHIP[st.stage]) + chip(st.workdays + " d") + "</div>"; }).join("") + '<div class="row"><button class="btn pri" ' + A("expandall") + ">Add all " + ed.steps.length + " tasks to the basket</button></div>" : "") + "</section>";
      return h;
    },
    right: function () {
      var r = curReq(); if (!r) return '<div class="hint">Select or start a request.</div>';
      var h = '<div class="rt-h">Skills for this request</div>' + skillPick(r, "clarify", "Clarify", skillOptions("clarify", r.skills.clarify)) + skillPick(r, "design", "System design", skillOptions("design", r.skills.design)) + skillPick(r, "review", "Doc review", skillOptions("review", r.skills.review));
      h += '<div class="rt-h">Design advice</div>' + (r.advice.length ? r.advice.map(function (a) { return '<div class="inner sm13">' + esc(a.body) + '<div class="row" style="margin-top:6px">' + chip(a.source_skill || "advice") + (a.approved ? chip("adopted", "green") : '<button class="btn sm" ' + A("addop", [{ op: "advice.adopt", id: a.id }, "Adopt advice #" + a.id]) + ">Adopt</button>") + "</div></div>"; }).join("") : '<div class="hint">No advice yet. Use "Design with /' + esc(r.skills.design) + '" after the spec exists.</div>');
      h += '<div class="rt-h">Status</div>' + '<label class="fld">Request status<select ' + A("setReqStatus", r.id) + ">" + ["intake", "clarifying", "spec", "review", "done", "abandoned"].map(function (s) { return '<option value="' + s + '"' + (r.status === s ? " selected" : "") + ">" + REQ_LABEL[s] + "</option>"; }).join("") + "</select></label>";
      if (r.feature) h += '<div class="kv"><div>Feature</div><div><a href="#features" ' + A("selFeat", r.feature.id) + ">" + esc(r.feature.id + " " + r.feature.title) + "</a></div></div>";
      return h + '<div class="hint">The page is a snapshot. After the agent changes something, it rebuilds the view and republishes the artifact.</div>';
    }
  };
  function findingStatus(f) {                                      // the status after the basket is applied
    var s = f.status; B.ops().forEach(function (o) { if (o.op === "finding.set" && o.id === f.id) s = o.status; }); return s;
  }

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
    var nodes = d.nodes.map(function (n) { var p = pos[n.id]; return '<button class="anode k-' + n.kind + '" style="left:' + p.x + "px;top:" + p.y + 'px" aria-pressed="' + (S.archNode === n.id) + '" ' + A("archnode", n.id) + "><b>" + esc(n.id + " " + n.name) + "</b><span>" + esc(n.descr || "") + "</span></button>"; }).join("");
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
          '<p class="hint">This diagram is read-only. To change it, ask the agent in the Cowork chat or press "Ask agent to design" / "Ask agent to redraw". Click a box to see which feature assessments use it.</p></section>';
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
      h += '<div class="rt-h">Feature assessments</div><div class="hint">For each feature, the agent checks whether the diagram has a matching component and whether company infra can support it.</div>';
      if (S.archNode && d) { var n = byId(d.nodes, S.archNode); if (n) h += '<div class="inner sm13"><b>' + esc(n.id + " " + n.name) + "</b> " + chip({ self: "Ours", infra: "Company infra", external: "External" }[n.kind] || n.kind, { self: "blue", infra: "amber", external: "gray" }[n.kind]) + "<br>" + esc(n.descr || "") + '<div class="row" style="margin-top:6px"><button class="btn sm" ' + A("archnode", n.id) + ">Clear selection</button></div></div>"; }
      var ass = d ? d.assessments : [];
      h += ass.map(function (a) {
        var v = VERD[a.verdict] || [a.verdict, "gray"], hit = S.archNode && a.node_ids.indexOf(S.archNode) >= 0;
        return '<div class="rev"' + (hit ? ' style="border-color:var(--accent)"' : "") + '><div class="row"><b class="sm13">' + esc(a.feature_id + " " + (a.ftitle || "")) + "</b>" + chip(v[0], v[1]) + (a.stale ? chip("Stale", "terra") : "") + '</div><div class="small mute">Maps to ' + esc(a.node_ids.map(function (i) { var n = d && byId(d.nodes, i); return i + (n ? " " + n.name : ""); }).join(", ") || "-") + '</div><div class="sm13">' + esc(a.rationale) + "</div></div>";
      }).join("") || '<div class="hint">No assessments yet.</div>';
      return h;
    }
  };

  // ---------- page: Handoff ----------
  function stagedIds(scn, sc) { var all = load("handoff:stage", {}); return all[scn] || sc.items.map(function (i) { return i.id; }); }
  function setStaged(scn, ids) { var all = load("handoff:stage", {}); all[scn] = ids; save("handoff:stage", all); }
  function hScn() { return D.handoff.scenarios[P.hScn] ? P.hScn : (D.handoff.scenarios.task ? "task" : Object.keys(D.handoff.scenarios)[0]); }
  var HAND = {
    head: function () { return { title: "Handoff", sub: "Hand a task or a feature to a colleague or a Claude agent. The system prepares a packet, you confirm and send it, and it is only done when the other side confirms.", act: "" }; },
    left: function () { return setH("Hand off a") + ["task", "feature"].filter(function (k) { return D.handoff.scenarios[k]; }).map(function (k) { return '<button class="btn' + (hScn() === k ? " on" : "") + '" style="justify-content:flex-start;width:100%" aria-pressed="' + (hScn() === k) + '" ' + A("setScn", k) + ">" + esc(D.handoff.scenarios[k].label) + "</button>"; }).join(""); },
    center: function () {
      var H = D.handoff, scn = hScn(), sc = H.scenarios[scn]; if (!sc) return '<section class="sec"><div class="empty">Nothing to hand off.</div></section>';
      var ids = stagedIds(scn, sc), rs = H.remote_status || {}, rc = rs.code || {}, pending = D.tasks.filter(function (t) { return t.handoff_state === "pending"; });
      var h = '<section class="sec" aria-label="Handoff packet"><div class="sh"><h2>' + esc(sc.title) + "</h2>" + (D.sample ? chip("Sample data") : "") + '</div><div class="small mute">' + esc(sc.sub) + '</div><div class="rt-h">Packet contents (click to include or leave out)</div><div class="col">' +
        sc.items.map(function (i) { var on = ids.indexOf(i.id) >= 0; return '<button class="item' + (on ? "" : " off") + '" aria-pressed="' + on + '" ' + A("hitem", [scn, i.id]) + '><span class="bx" aria-hidden="true">' + (on ? "✓" : "") + '</span><span class="tx"><b>' + esc(i.title) + "</b><span>" + esc(i.desc) + "</span></span>" + chip(i.chip) + "</button>"; }).join("") +
        '</div><div class="rt-h">Generated handoff note (preview)</div><div class="preview">' + esc(sc.preview.join("\n")) + "</div></section>";
      h += '<section class="sec" aria-label="Status"><div class="sh"><h2>Submission status</h2>' + chip("ahead " + (rc.ahead || 0) + " · behind " + (rc.behind || 0) + (rc.acked ? " · last ack " + rc.acked : " · no ack yet")) + "</div>" +
        (H.outbox_unacked.length ? H.outbox_unacked.map(function (o) { return '<div class="inner"><div class="row"><b class="mono small">' + esc(o.file) + '</b><span class="sp"></span><button class="btn sm" ' + A("copypk", o.file) + ">Copy packet</button></div></div>"; }).join("") : '<div class="hint">No packet is waiting to be pasted to the other side yet. "Send handoff" puts a handoff.commit into the basket; after Claude builds the packet it appears here.</div>') +
        (pending.length ? '<div class="rt-h">Waiting for confirmation</div>' + pending.map(function (t) { return '<div class="li"><div style="flex:1"><b class="mono sm13">' + t.id + "</b> " + esc(t.title) + '<div class="small mute">→ ' + esc(t.handoff_to) + '</div></div><button class="btn sm" ' + A("addop", [{ op: "handoff.confirm", id: t.id }, t.id + " handoff confirmed"]) + ">Confirmed</button></div>"; }).join("") : "") +
        (H.log.length ? '<div class="rt-h">Packet log</div><div class="scrollx"><table><tr><th>id</th><th>direction</th><th>with</th><th>commit</th></tr>' + H.log.slice(-8).reverse().map(function (e) { return '<tr><td class="mono">' + esc(e.id) + "</td><td>" + chip(e.dir === "out" ? "sent" : "received", e.dir === "out" ? "blue" : "green") + "</td><td>" + esc(e.to || e.from) + '</td><td class="mono">' + esc((e.commit || "").slice(0, 8)) + "</td></tr>"; }).join("") + "</table></div>" : "") + "</section>";
      h += '<section class="sec" aria-label="Entry points"><div class="sh"><h2>Where to start a handoff</h2></div><div class="grid"><div class="inner sm13"><b>A task card on the Board</b><br>The details panel has "Hand off". A handed-off card shows "awaiting confirmation".<br><a href="#main">Go to Board</a></div><div class="inner sm13"><b>A row on the Timeline</b><br>"Hand off" on the right packs the task with its prerequisites and schedule.<br><a href="#timeline">Go to Timeline</a></div><div class="inner sm13"><b>A feature on the Feature Map</b><br>Hand off a feature with its Feature Map slice, spec and tasks.<br><a href="#features">Go to Feature Map</a></div></div></section>';
      return h;
    },
    right: function () {
      var H = D.handoff, scn = hScn(), sc = H.scenarios[scn]; if (!sc) return "";
      var ids = stagedIds(scn, sc), rs = H.remote_status || {}, ahead = (rs[S.h.to] || {}).ahead || 0;
      var op = { op: "handoff.commit", to: S.h.to, scenario: scn, task_id: sc.task_id, feature: sc.feature, items: ids, message: S.h.note || sc.title };
      if (ahead && S.h.stack) op.stack = true;
      var h = '<div class="rt-h">Hand off to</div><label class="fld">Receiver<select data-bind="h.to">' + H.receivers.map(function (r) { return '<option value="' + esc(r.id) + '"' + (S.h.to === r.id ? " selected" : "") + ">" + esc(r.label) + "</option>"; }).join("") + "</select></label>" +
        '<label class="fld">Note for the receiver<textarea data-bind="h.note" placeholder="For example: read the decisions first, then the risks">' + esc(S.h.note) + "</textarea></label>" +
        (ahead ? '<label class="chk"><input type="checkbox" data-bind="h.stack" ' + (S.h.stack ? "checked" : "") + '> The previous packet is not confirmed yet; send anyway (stack)</label>' : "") +
        '<div class="row"><button class="btn' + (S.h.preview ? " on" : "") + '" aria-pressed="' + S.h.preview + '" ' + A("hprev") + '>Preview</button><button class="btn pri" ' + A("hsend", op) + ">Send handoff</button></div>" + (S.h.preview ? '<pre class="code" id="oppreview">' + esc(JSON.stringify(op)) + "</pre>" : "");
      if (S.sent) h += '<div class="okbar" role="status">Sent, waiting for the other side to confirm</div><ol class="stepl"><li>Handoff added to the basket</li><li>The receiver confirms</li><li>Ownership and schedule move over</li></ol>';
      return h + '<div class="hint">Until the receiver confirms you stay the owner; after that, notifications, schedule failures and reviews go to the new owner.</div>';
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

  var PG = { request: REQUEST, main: BOARD, timeline: TIMELINE, features: FEATURES, arch: ARCH, handoff: HAND, report: REPORT };
  var NAVBADGE = function () { return { request: R.list.reduce(function (n, r) { return n + (r.open_findings || 0); }, 0), main: D.tasks.filter(function (t) { return t.approval === "pending"; }).length, features: F.blocked.length, arch: pendInfra().length, report: D.report.kpi.risks }; };

  // ---------- shell ----------
  function focusOn() { return P.left === "rail" && P.right === "closed"; }
  function headerHtml() {
    var n = B.count(), full = P.left === "full", open = P.right === "open";
    return '<button class="btn hd" aria-expanded="' + full + '" aria-controls="left" ' + A("togLeft") + ">" + icon(full ? ARROW_L : ARROW_R, 2, "ico18") + (full ? "Collapse options" : "Expand options") + "</button>" +
      '<span class="name">' + esc(D.project) + "</span>" + (D.sample ? chip("Sample data") : "") + '<span class="sp"></span><span class="meta">Local SQLite · ' + esc(D.db_name) + '</span><span class="meta">rev ' + D.rev + " · " + esc(D.generated_at.slice(5, 16).replace("-", "/")) + " · read-only snapshot</span>" +
      (PERSIST ? "" : '<span class="nosave" role="status">Not saved this session</span>') +
      '<button class="btn hd" aria-expanded="' + S.drawer + '" aria-controls="drawer" ' + A("drawer") + ">Basket" + (n ? ' <span class="badge" aria-label="' + n + ' changes">' + n + "</span>" : "") + "</button>" +
      '<button class="btn hd' + (focusOn() ? " on" : "") + '" aria-pressed="' + focusOn() + '" ' + A("focus") + ">Focus mode</button>" +
      '<button class="btn hd" aria-expanded="' + open + '" aria-controls="right" ' + A("togRight") + ">" + (open ? "Hide details" : "Show details") + icon(open ? ARROW_R : ARROW_L, 2, "ico18") + "</button>";
  }
  function navHtml(r) {
    var bd = NAVBADGE();
    return '<nav class="nav" aria-label="Pages"><div class="nav-h">Pages</div>' + PAGES.map(function (p) {
      return '<a href="#' + p[0] + '"' + (p[0] === r ? ' aria-current="page"' : "") + (P.left === "rail" ? ' title="' + p[1] + '" aria-label="' + p[1] + '"' : "") + ">" + icon(ICON[p[0]]) + '<span class="navtxt">' + p[1] + "</span>" + (bd[p[0]] && P.left === "full" ? ' <span class="chip chip-terra" style="margin-left:auto">' + bd[p[0]] + "</span>" : "") + "</a>";
    }).join("") + "</nav>";
  }
  function draw() {
    var r = route(), pg = PG[r], sc = [$left.scrollTop, $center.scrollTop, $right.scrollTop], act = document.activeElement, fid = act && act.getAttribute && act.getAttribute("data-act") ? act.getAttribute("data-act") + "|" + (act.getAttribute("data-p") || "") : null, was = act && act.id;
    var hd = pg.head();
    $top.innerHTML = headerHtml();
    $left.className = "left" + (P.left === "rail" ? " rail" : "");
    var lf = pg.left();
    $left.innerHTML = navHtml(r) + (P.left === "full" && lf ? '<div class="settings"><div class="set-h" style="margin:0">View settings</div>' + lf + "</div>" : "");
    $center.innerHTML = '<div class="head"><div class="t"><h1>' + esc(hd.title) + '</h1><p class="sub">' + esc(hd.sub) + '</p></div><div class="act">' + (hd.act || "") + "</div></div>" + pg.center();
    $right.className = "right" + (P.right === "open" ? "" : " closed");
    $right.innerHTML = P.right === "open" ? pg.right() + '<div class="rt-note">This page only shows data. Buttons that change data just add to the basket; paste the basket to Claude to apply it.</div>' : "";
    $left.scrollTop = sc[0]; $center.scrollTop = sc[1]; $right.scrollTop = sc[2];
    if (fid) { var els = document.querySelectorAll("[data-act]"); for (var i = 0; i < els.length; i++) if (els[i].getAttribute("data-act") + "|" + (els[i].getAttribute("data-p") || "") === fid) { els[i].focus(); break; } }
    else if (was) { var e2 = document.getElementById(was); if (e2) e2.focus(); }
    document.title = hd.title + " · " + D.project;
    drawDrawer();
  }
  function drawDrawer() {
    if (!S.drawer) { $drawer.style.display = "none"; $drawer.innerHTML = ""; return; }
    $drawer.style.display = "flex";
    var ops = B.ops(), txt = ops.length ? B.prompt() : "";
    $drawer.innerHTML = '<header><h2>Change basket</h2>' + chip(ops.length + " changes") + (ops.length ? chip("~" + Math.ceil(txt.length / 1024) + " KB") : "") + '<span class="sp"></span><button class="btn sm" ' + A("drawer") + ' aria-label="Close the basket">✕</button></header><div class="dbody">' +
      (B.swept ? '<div class="okbar">The previous batch was already applied, so the basket was emptied</div>' : "") + (ops.length > 0 && txt.length > 20480 ? '<div class="warnbar">Over 20 KB: consider sending two smaller batches.</div>' : "") +
      (ops.length ? ops.map(function (o, i) { return '<div class="li"><div style="flex:1"><div class="sm13">' + esc(o._label || o.op) + '</div><div class="mono small mute">' + esc(o.op) + '</div></div><button class="btn sm" ' + A("rmop", i) + ' aria-label="Remove this change">✕</button></div>'; }).join("") : '<div class="empty">Empty. Buttons on the page add their changes here first.</div>') +
      (ops.length ? '<label class="fld">Note<input type="text" id="bnote" value="' + esc(B.state.note) + '"></label><label class="fld">On conflict (the database changed since this snapshot)<select id="bconf"><option value="skip"' + (B.state.on_conflict === "skip" ? " selected" : "") + ">Skip that change and report it (recommended)</option><option value=\"warn\"" + (B.state.on_conflict === "warn" ? " selected" : "") + ">Apply anyway with a warning</option><option value=\"abort\"" + (B.state.on_conflict === "abort" ? " selected" : "") + ">Abort the whole batch</option></select></label><label class=\"fld\">Text to paste into Cowork (or select all and copy)<textarea id=\"bout\" readonly style=\"min-height:150px\" class=\"mono\">" + esc(txt) + "</textarea></label>" : "") + "</div>" +
      (ops.length ? "<footer><button class=\"btn pri\" " + A("copyprompt") + ">Copy for Cowork</button><button class=\"btn\" " + A("copyjson") + ">Copy JSON only</button><button class=\"btn\" " + A("clearb") + ">Clear</button></footer>" : "") +
      '<div class="hint" style="padding:0 16px 12px">This page is a read-only snapshot (rev ' + D.rev + "). After applying, ask Claude to rebuild the view.</div>";
    var ta = $drawer.querySelector("#bout"); if (ta) ta.addEventListener("focus", function () { ta.select(); });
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
    gohand: function (p) { setP("hScn", D.handoff.scenarios[p] ? p : "task"); },
    // feature map
    setFmView: function (p) { setP("fmView", p); }, setFmStatus: function (p, el) { setP("fmStatus", el.value); }, togFmDone: function () { setP("fmHideDone", !P.fmHideDone); },
    selFeat: function (p) { selectItem("features", p); },
    setFeatStatus: function (p, el) { var f = feat(p); if (el.value === f.status) return; add({ op: "feature.set", id: p, status: el.value, expect: { status: f.status } }, p + " status " + f.status + " → " + el.value); },
    addfeat: function () { form("New feature", [{ k: "title", label: "Title" }, { k: "summary", label: "What it does", type: "textarea" }, { k: "parent", label: "Parent feature (optional)", type: "select", options: [{ v: "", l: "(top level)" }].concat(featOptions()) }], function (v) { if (!v.title) { toast("Please enter a title"); return false; } var o = { op: "feature.add", title: v.title }; if (v.summary) o.summary = v.summary; if (v.parent) o.parent = v.parent; add(o, "New feature " + v.title); }); },
    addSub: function (p) { form("New sub-feature of " + p, [{ k: "title", label: "Title" }, { k: "summary", label: "What it does", type: "textarea" }], function (v) { if (!v.title) { toast("Please enter a title"); return false; } var o = { op: "feature.add", title: v.title, parent: p }; if (v.summary) o.summary = v.summary; add(o, "New sub-feature " + v.title + " under " + p); }); },
    addDep: function (p) { form(p + " needs…", [{ k: "after", label: "Build this first", type: "select", options: featOptions(p) }], function (v) { add({ op: "feature.dep.add", feature: p, after: v.after }, p + " needs " + v.after); }); },
    unlinkDep: function (p) { add({ op: "feature.dep.remove", feature: p[0], after: p[1] }, p[0] + " no longer needs " + p[1]); },
    linkTask: function (p) { var f = feat(p); form("Link a task to " + p, [{ k: "task", label: "Task", type: "select", options: D.tasks.filter(function (t) { return f.own_tasks.indexOf(t.id) < 0; }).map(function (t) { return { v: t.id, l: t.id + " " + t.title }; }) }], function (v) { if (!v.task) return false; add({ op: "feature.tasks", id: p, add: [v.task] }, "Link " + v.task + " to " + p); }); },
    unlinkTask: function (p) { add({ op: "feature.tasks", id: p[0], remove: [p[1]] }, "Unlink " + p[1] + " from " + p[0]); },
    featRemove: function (p) { add({ op: "feature.remove", id: p, confirm: true }, "Delete feature " + p); },
    featRequest: function (p) { var f = feat(p); add({ op: "request.start", title: f.title, feature: p }, "Start a request for " + p + " " + f.title); },
    // request & design
    selReq: function (p) { selectItem("request", p); },
    newreq: function () { form("New request", [{ k: "title", label: "Title" }, { k: "feature", label: "Related feature (optional)", type: "select", options: [{ v: "", l: "(none)" }].concat(featOptions()) }], function (v) { if (!v.title) { toast("Please enter a title"); return false; } var o = { op: "request.start", title: v.title }; if (v.feature) o.feature = v.feature; add(o, "Start request " + v.title); }); },
    cpq: function (p) { doCopy(reqPrompt(p[0], p[1] ? R.detail[p[1]] : null)); },
    setReqSkill: function (p, el) { var r = R.detail[p[0]]; if (el.value === r.skills[p[1]]) return; add({ op: "request.skill", request: p[0], role: p[1], skill: el.value }, p[0] + " " + p[1] + " skill → /" + el.value); },
    setReqStatus: function (p, el) { var r = R.detail[p]; if (el.value === r.status) return; add({ op: "request.set", id: p, status: el.value, expect: { status: r.status } }, p + " status " + r.status + " → " + el.value); },
    finding: function (p) { add({ op: "finding.set", id: p[0], status: p[1] }, "Finding #" + p[0] + " " + p[1]); },
    proposal: function (p) { add({ op: "request.proposal", request: p[0], temp_id: p[1], decision: p[2] }, p[1] + " " + p[2]); },
    expandall: function () { var ed = D.expand_draft; ed.steps.forEach(function (st) { var o = { op: "task.add", title: st.title, stage: st.stage, spec_id: ed.spec, note: "Estimated " + st.workdays + " working days" }; if (ed.parent_task) o.parent_id = ed.parent_task; B.addOp(o, "New task: " + st.title); }); toast(ed.steps.length + " tasks added to the basket"); },
    // architecture
    archnode: function (p) { S.archNode = S.archNode === p ? null : p; if (S.archNode && P.right !== "open") setP("right", "open"); },
    diff: function (p) { S.diff = p; if (p && P.right !== "open") setP("right", "open"); },
    pickAsset: function (p) { var a = byId(AR.assets, p[0]); if (p[1] === "reference") add({ op: "asset.select", id: p[0], kind: "reference", selected: !p[2] }, (p[2] ? "Turn off " : "Turn on ") + a.name); else if (!p[2]) add({ op: "asset.select", id: p[0], kind: p[1] }, "Use /" + a.name + " as the " + (p[1] === "drawing_skill" ? "drawing" : "system-design") + " skill"); },
    designArch: function () { var ds = AR.design_skills.filter(assetSelected)[0], dr = AR.drawing_skills.filter(assetSelected)[0]; add({ op: "arch.design" }, "Ask the agent to design the architecture with /" + (ds ? ds.name : "plan-system-design") + " and draw it with /" + (dr ? dr.name : "diagram-design")); },
    infrasync: function () { form("Sync the infra catalog", [{ k: "file", label: "Catalog file path", value: "arch/reference/infra-catalog-next.json" }], function (v) { add({ op: "infra.sync", file: v.file }, "Sync " + v.file); }); },
    // handoff
    setScn: function (p) { setP("hScn", p); S.sent = false; },
    hitem: function (p) { var sc = D.handoff.scenarios[p[0]], ids = stagedIds(p[0], sc).slice(), i = ids.indexOf(p[1]); if (i >= 0) ids.splice(i, 1); else ids.push(p[1]); setStaged(p[0], ids); },
    hprev: function () { S.h.preview = !S.h.preview; },
    hsend: function (p) { add(p, "Hand off to " + p.to + ": " + D.handoff.scenarios[hScn()].label); S.sent = true; },
    copypk: function (p) { var o = byId(D.handoff.outbox_unacked.map(function (x) { return { id: x.file, text: x.text }; }), p); if (o) doCopy(o.text); },
    // report
    setAlgo: function (p) { setP("algo", p); }, togRem: function () { setP("showRem", !P.showRem); },
    // basket
    rmop: function (p) { B.removeAt(p); }, clearb: function () { B.clear(); },
    copyprompt: function () { doCopy(B.prompt()); }, copyjson: function () { doCopy(B.json()); }
  };
  function run(el) { var f = ACT[el.getAttribute("data-act")], p = el.getAttribute("data-p"); if (!f) return; f(p ? JSON.parse(p) : undefined, el); if (!$over.querySelector(".modal")) draw(); }
  document.addEventListener("click", function (e) {
    var row = e.target.closest && e.target.closest(".trow[data-row]");
    var el = e.target; while (el && el !== document && !(el.getAttribute && el.getAttribute("data-act"))) el = el.parentNode;
    if (el && el !== document) { if (el.tagName === "SELECT" || (el.tagName === "INPUT" && el.type !== "button") || el.disabled) return; return run(el); }
    if (row && !(e.target.closest && e.target.closest("a"))) { selectItem("timeline", row.getAttribute("data-row")); draw(); }
  });
  document.addEventListener("keydown", function (e) {
    var t = e.target;
    if ((e.key === "Enter" || e.key === " ") && t.getAttribute && t.getAttribute("role") === "button" && t.tagName === "DIV" && t.getAttribute("data-act")) { e.preventDefault(); run(t); return; }
    if (e.key === "Escape" && S.drawer && !$over.firstChild) { S.drawer = false; draw(); }
  });
  document.addEventListener("change", function (e) {
    var el = e.target;
    if (el.id === "bnote") return B.setNote(el.value);
    if (el.id === "bconf") return B.setConflict(el.value);
    if (el.getAttribute("data-note")) { NOTES[el.getAttribute("data-note")] = el.value; if (!el.value) delete NOTES[el.getAttribute("data-note")]; save("notes", NOTES); return; }
    var bind = el.getAttribute("data-bind");
    if (bind) { setBind(bind, el.type === "checkbox" ? el.checked : el.value); if (el.tagName === "SELECT" || el.type === "checkbox") draw(); return; }
    if ((el.tagName === "SELECT" || el.tagName === "INPUT") && el.getAttribute("data-act")) run(el);
  });
  document.addEventListener("input", function (e) {
    var el = e.target, bind = el.getAttribute && el.getAttribute("data-bind");
    if (bind && el.type !== "checkbox" && el.tagName !== "SELECT") setBind(bind, el.value);
  });
  function setBind(path, v) { var p = path.split("."), o = S; for (var i = 0; i < p.length - 1; i++) o = o[p[i]]; o[p[p.length - 1]] = v; }

  // ---------- board drag and drop (adds changes to the basket only) ----------
  function colOf(t) { while (t && t !== document && !(t.getAttribute && t.getAttribute("data-col"))) t = t.parentNode; return t && t !== document ? t : null; }
  function clearOver() { var o = document.querySelectorAll(".bcol.over"); for (var i = 0; i < o.length; i++) o[i].classList.remove("over"); }
  document.addEventListener("dragstart", function (e) {
    var c = e.target.closest && e.target.closest(".kcard[data-card]"); if (!c) return;
    S.drag = c.getAttribute("data-card"); c.classList.add("dragging");
    try { e.dataTransfer.setData("text/plain", S.drag); e.dataTransfer.effectAllowed = "move"; } catch (x) { /* ignore */ }
  });
  document.addEventListener("dragover", function (e) { var c = colOf(e.target); if (!c || !S.drag) return; e.preventDefault(); try { e.dataTransfer.dropEffect = "move"; } catch (x) { /* ignore */ } if (!c.classList.contains("over")) { clearOver(); c.classList.add("over"); } });
  document.addEventListener("dragleave", function (e) { var c = colOf(e.target); if (c && !c.contains(e.relatedTarget)) c.classList.remove("over"); });
  document.addEventListener("dragend", function () { S.drag = null; clearOver(); var d = document.querySelectorAll(".kcard.dragging"); for (var i = 0; i < d.length; i++) d[i].classList.remove("dragging"); });
  document.addEventListener("drop", function (e) {
    var c = colOf(e.target); if (!c || !S.drag) return;
    e.preventDefault(); var id = S.drag, key = c.getAttribute("data-col"), field = P.group === "stage" ? "stage" : "status", t = task(id); S.drag = null; clearOver();
    if (!t) return;
    if (eff(t)[field] === key) return draw();
    if (field === "status" && key === "done" && t.approval === "pending") { toast(id + " is waiting for approval; approve it first"); return draw(); }
    setTaskField(id, field, key, id + " → " + (field === "status" ? STATUS[key] : key));
    S.sel.main = id; draw();
  });

  B.on(function () { if (!$over.querySelector(".modal")) draw(); });
  window.addEventListener("hashchange", function () { setP("page", route()); draw(); window.scrollTo(0, 0); $center.scrollTop = 0; });
  draw();
})();
