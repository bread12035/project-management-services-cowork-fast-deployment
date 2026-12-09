/* app.js — 9 頁唯讀畫面（暖紙 Ivory、三欄外殼）。資料來自內嵌的 #pm-data；
 * 所有「改資料」的按鈕只會把 op 放進指令籃（basket.js）；左右欄、分組、篩選這類「怎麼看」只存 prefs（localStorage），不產生 op。 */
(function () {
  "use strict";
  var D = JSON.parse(document.getElementById("pm-data").textContent);
  var CFG = D.config || { layout: { left: "full", right: "open" } };
  var B = new window.PMBasket({ project: D.project, db_name: D.db_name, rev: D.rev, applied_batches: D.applied_batches });
  var ST = window.PMBasket.store, PERSIST = window.PMBasket.persistent;
  var $top = document.getElementById("top"), $left = document.getElementById("left"), $center = document.getElementById("center"), $right = document.getElementById("right");
  var $over = document.getElementById("over"), $drawer = document.getElementById("drawer");

  // ---------- 小工具 ----------
  var STATUS = { backlog: "Backlog", todo: "待辦", doing: "進行中", review: "Review", done: "完成" }, SORDER = ["backlog", "todo", "doing", "review", "done"];
  var STAGES = ["需求", "設計", "開發", "Refactor", "測試", "驗證"];
  var STAGE_CHIP = { "需求": "blue", "設計": "amber", "開發": "green", "測試": "purple", "驗證": "gray", Refactor: "pink" };
  var FST = { done: ["完成", "st-done"], doing: ["進行中", "st-doing"], review: ["Review", "st-review"], draft: ["草稿", "st-review"], todo: ["未開始", "st-todo"] };
  var PAGES = [
    ["req", "Requirement Clarification", "M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6"], ["main", "看板", "M4 5h4v14H4zM10 5h4v9h-4zM16 5h4v12h-4z"], ["timeline", "時程", "M4 6h10M8 12h12M6 18h9"],
    ["dag", "需求 DAG", "M3 10h6v4H3zM15 4h6v4h-6zM15 16h6v4h-6zM9 12h3l3-6M12 12l3 6"], ["sdd", "SDD Session", "M4 5h16v11H9l-5 4z"],
    ["arch", "系統架構", "M12 3l9 5-9 5-9-5zM3 13l9 5 9-5"],
    ["dreaming", "Dreaming", "M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"], ["handoff", "交接", "M4 8h14l-3-3M20 16H6l3 3"], ["report", "報告", "M5 20V10M12 20V4M19 20v-7"]];
  var ARROW_L = "M15 6l-6 6 6 6", ARROW_R = "M9 6l6 6-6 6";

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function A(name, p) { return 'data-act="' + name + '"' + (p === undefined ? "" : ' data-p="' + esc(JSON.stringify(p)) + '"'); }
  function chip(t, k) { return '<span class="chip chip-' + (k || "gray") + '">' + esc(t) + "</span>"; }
  function byId(list, id) { for (var i = 0; i < list.length; i++) if (list[i].id === id) return list[i]; return null; }
  function task(id) { return byId(D.tasks, id); }
  function md(s) { return s ? String(s).slice(5, 10).replace("-", "/") : "—"; }
  function dnum(s) { var p = String(s).slice(0, 10).split("-"); return Math.round(Date.UTC(+p[0], +p[1] - 1, +p[2]) / 864e5); }
  function dstr(n) { var d = new Date(n * 864e5); return (d.getUTCMonth() + 1 < 10 ? "0" : "") + (d.getUTCMonth() + 1) + "/" + (d.getUTCDate() < 10 ? "0" : "") + d.getUTCDate(); }
  function icon(d, sw, cls) { return '<svg class="' + (cls || "ico") + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="' + (sw || 1.8) + '" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' + d + '"/></svg>'; }
  function toast(t) { var e = document.createElement("div"); e.className = "toast"; e.setAttribute("role", "status"); e.textContent = t; document.body.appendChild(e); setTimeout(function () { e.remove(); }, 2200); }
  function add(op, label) { var r = B.addOp(op, label); toast(r === "cancelled" ? "已抵銷指令籃裡相反的操作" : r === "merged" ? "已合併到指令籃" : "已放進指令籃"); }
  function opJson(o) { return JSON.stringify(o); }
  function opBox(o) { return '<div class="small mute">按下按鈕後，放進指令籃的內容：</div><pre class="code" id="oppreview">' + esc(opJson(o)) + "</pre>"; }
  function stChip(s) { return chip(STATUS[s] || s, { done: "green", doing: "blue", review: "amber" }[s] || "gray"); }
  function fChip(s) { var f = FST[s] || [s, "st-todo"]; return '<span class="chip ' + ({ done: "chip-green", doing: "chip-blue", review: "chip-amber", draft: "chip-amber" }[s] || "chip-gray") + '">' + f[0] + "</span>"; }
  function isPend(id) { return B.ops().some(function (o) { return o.id === id || o.task === id || o.feature === id; }); }
  function pendMark(id) { return isPend(id) ? ' <span class="chip pendmark">待送出</span>' : ""; }

  // ---------- prefs（只存「怎麼看」，不進 db、不產生 op）----------
  var KEYP = function (n) { return "pm:" + D.project + ":" + n; };
  function load(n, def) { try { var s = ST.get(KEYP(n)); if (s) return JSON.parse(s); } catch (e) { /* ignore */ } return def; }
  function save(n, v) { try { ST.set(KEYP(n), JSON.stringify(v)); } catch (e) { /* ignore */ } }
  var DEF = { page: "req", req: "", fcollapse: false, left: "full", right: "open", group: "status", stage: "all", owner: "all", showPct: true, showSpec: true,
    tlRange: "all", tlPrereq: true, tlMine: false, dagStatus: { done: true, doing: true, review: true, todo: true }, dagCrit: false, dagVer: "current",
    hScn: "task", algo: "", showRem: false, dreamScope: { project: true, folder: true, inbox: true } };
  var saved = load("prefs", null), P = {}, k0;
  for (k0 in DEF) P[k0] = saved && saved[k0] !== undefined && typeof saved[k0] === typeof DEF[k0] ? saved[k0] : DEF[k0];
  P.dagStatus = Object.assign({}, DEF.dagStatus, saved && saved.dagStatus); P.dreamScope = Object.assign({}, DEF.dreamScope, saved && saved.dreamScope);
  if (!(saved && (saved.left === "full" || saved.left === "rail"))) P.left = (CFG.layout && CFG.layout.left) || "full";
  if (!(saved && (saved.right === "open" || saved.right === "closed"))) P.right = window.innerWidth < 1100 ? "closed" : ((CFG.layout && CFG.layout.right) || "open");   // 只在第一次載入時決定
  if (!P.algo) P.algo = (D.config && D.config.completion_method) || "average";
  function setP(k, v) { P[k] = v; save("prefs", P); }
  save("prefs", P);

  // seen：自上次來訪的新增／變更
  var CH = {}, seen = load("seen", null);
  (function () { var cur = {}; D.tasks.forEach(function (t) { cur[t.id] = [t.status, t.pct, t.owner, t.start_date, t.end_date, t.approval, t.handoff_state].join("|"); });
    if (seen && seen.tasks) for (var id in cur) if (seen.tasks[id] !== cur[id]) CH[id] = seen.tasks[id] ? "變更" : "新增";
    save("seen", { last_seen_rev: D.rev, tasks: cur }); })();
  var NOTES = load("notes", {});

  // ---------- 暫存狀態（不存）----------
  var S = { sel: { main: "T-103", timeline: "T-105", dag: "F1-3" }, shift: 3, newFeat: "", cmp: false, archNode: null, diff: null, resolution: {}, sddAns: "", planPrev: false,
    h: { to: "person:同事 A", when: "確認後立即生效", role: "保留唯讀", note: "", stack: false, preview: false }, sent: false, drawer: false, fr: { e: {}, a: {}, sk: {}, open: {} }, fsel: 0, scrollTo: 0 };
  function route() { var r = (location.hash || "").replace(/^#\/?/, ""); return PG[r] ? r : (PG[P.page] ? P.page : "main"); }

  // ---------- 表單 modal ----------
  function closeModal() { $over.innerHTML = ""; draw(); }
  function form(title, fields, submit, btn, extra) {
    var h = '<div class="modal-bg"><div class="modal" role="dialog" aria-modal="true" aria-label="' + esc(title) + '"><h2>' + esc(title) + "</h2>" + (extra || "");
    fields.forEach(function (f) {
      h += '<label class="f">' + esc(f.label) + "</label>";
      if (f.type === "select") h += '<select name="' + f.k + '">' + f.options.map(function (o) { var v = o.v !== undefined ? o.v : o, l = o.l !== undefined ? o.l : o; return '<option value="' + esc(v) + '"' + (String(v) === String(f.value) ? " selected" : "") + ">" + esc(l) + "</option>"; }).join("") + "</select>";
      else if (f.type === "textarea") h += '<textarea name="' + f.k + '">' + esc(f.value || "") + "</textarea>";
      else h += '<input name="' + f.k + '" type="' + (f.type || "text") + '" value="' + esc(f.value == null ? "" : f.value) + '"' + (f.ph ? ' placeholder="' + esc(f.ph) + '"' : "") + ' style="width:100%">';
    });
    h += '<div class="row" style="margin-top:12px"><span class="sp"></span><button class="btn" data-m="cancel">取消</button><button class="btn pri" data-m="ok">' + esc(btn || "放進指令籃") + "</button></div></div></div>";
    $over.innerHTML = h;
    var root = $over.firstChild, first = root.querySelector("input,select,textarea"); if (first) first.focus();
    root.addEventListener("click", function (e) {
      var m = e.target.getAttribute && e.target.getAttribute("data-m");
      if (e.target === root || m === "cancel") return closeModal();
      if (m === "ok") { var v = {}; fields.forEach(function (f) { var el = root.querySelector('[name="' + f.k + '"]'); v[f.k] = el ? el.value : ""; }); if (submit(v) !== false) closeModal(); }
    });
    root.addEventListener("keydown", function (e) { if (e.key === "Escape") closeModal(); });
  }
  function taskModal(id) {
    var o = task(id), deps = o.deps || [], others = D.tasks.filter(function (x) { return x.id !== id; });
    function fld(k, label, type, val, opts) {
      var c = '<div class="fld"><label for="f_' + k + '">' + label + "</label>";
      if (type === "select") c += '<select id="f_' + k + '" name="' + k + '">' + opts.map(function (x) { var v = x.v || x, l = x.l || x; return '<option value="' + v + '"' + (v === val ? " selected" : "") + ">" + l + "</option>"; }).join("") + "</select>";
      else c += '<input id="f_' + k + '" name="' + k + '" type="' + type + '" value="' + esc(val) + '">';
      return c + "</div>";
    }
    var h = '<div class="modal-bg"><div class="modal" role="dialog" aria-modal="true" aria-label="編輯 ' + id + '"><div class="row"><h2>' + esc(id) + " " + esc(o.title) + '</h2><span class="sp"></span><button class="btn sm" data-m="cancel" aria-label="關閉">✕</button></div>' +
      '<div class="small mute">只會把修改放進指令籃，不會改這裡的資料。</div>' +
      '<div class="row sm13">前置：' + (deps.length ? deps.map(function (d) { return chip(d) + '<button class="btn sm" data-rm="' + d + '" aria-label="移除前置 ' + d + '">✕</button>'; }).join(" ") : "無") + "</div>" +
      '<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px 12px">' +
      fld("status", "狀態", "select", o.status, SORDER.map(function (k) { return { v: k, l: STATUS[k] }; })) + fld("pct", "進度 %", "number", o.pct) +
      fld("stage", "階段", "select", o.stage, STAGES) + fld("owner", "負責人", "text", o.owner || "") +
      fld("start_date", "開始", "date", o.start_date || "") + fld("end_date", "結束", "date", o.end_date || "") +
      fld("approval", "核准", "select", o.approval, ["none", "pending", "approved"]) + fld("title", "標題", "text", o.title) + "</div>" +
      '<div class="row" style="margin-top:8px"><button class="btn pri" data-m="save">儲存修改</button><label class="sr-only" for="f_dep">加前置任務</label><select id="f_dep" data-sel="dep"><option value="">＋前置任務…</option>' + others.map(function (x) { return '<option value="' + x.id + '">' + x.id + " " + esc(x.title) + "</option>"; }).join("") + "</select></div>" +
      '<div class="row">延後 <input data-days aria-label="工作天" type="number" value="1" style="width:72px"> 工作天 <button class="btn sm" data-m="shift">延後（連動後續）</button><button class="btn sm" data-m="early">提前</button><span class="sp"></span>' +
      (o.handoff_state === "pending" ? '<button class="btn sm" data-m="confirm">確認交接</button>' : "") + '<button class="btn sm" data-m="remove">刪除</button></div></div></div>';
    $over.innerHTML = h;
    var root = $over.firstChild;
    root.addEventListener("change", function (e) { if (e.target.getAttribute("data-sel") === "dep" && e.target.value) { add({ op: "dep.add", task: id, after: e.target.value }, id + " 前置 + " + e.target.value); closeModal(); } });
    root.addEventListener("keydown", function (e) { if (e.key === "Escape") closeModal(); });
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
    var f0 = root.querySelector("select,input"); if (f0) f0.focus();
  }
  function newTaskModal() {
    form("新增任務", [{ k: "title", label: "標題" }, { k: "stage", label: "階段", type: "select", options: STAGES, value: "開發" }, { k: "owner", label: "負責人" }, { k: "start_date", label: "開始", type: "date" }, { k: "end_date", label: "結束", type: "date" }, { k: "after", label: "前置任務（逗號分隔，可留空）", ph: "T-105,T-106" }], function (v) {
      if (!v.title) { toast("請填標題"); return false; }
      var o = { op: "task.add", title: v.title, stage: v.stage }; if (v.owner) o.owner = v.owner; if (v.start_date) o.start_date = v.start_date; if (v.end_date) o.end_date = v.end_date;
      var af = v.after.split(/[,，\s]+/).filter(Boolean); if (af.length) o.after = af;
      add(o, "新增任務 " + v.title);
    });
  }

  // ---------- 左欄控制項（四種）----------
  function selectCtl(label, act, val, opts) { return '<label class="fld">' + esc(label) + '<select ' + A(act) + ">" + opts.map(function (o) { return '<option value="' + esc(o[0]) + '"' + (String(o[0]) === String(val) ? " selected" : "") + ">" + esc(o[1]) + "</option>"; }).join("") + "</select></label>"; }
  function segCtl(label, act, val, opts) { return '<div class="fld" role="group" aria-label="' + esc(label) + '">' + esc(label) + '<div class="seg">' + opts.map(function (o) { return '<button class="btn' + (String(o[0]) === String(val) ? " on" : "") + '" aria-pressed="' + (String(o[0]) === String(val)) + '" ' + A(act, o[0]) + ">" + esc(o[1]) + "</button>"; }).join("") + "</div></div>"; }
  function switchCtl(label, act, on, sub, p) { return '<button class="switch" role="switch" aria-checked="' + !!on + '" ' + A(act, p) + "><span>" + esc(label) + (sub ? "<small>" + esc(sub) + "</small>" : "") + '</span><span class="tg"></span></button>'; }
  function chkCtl(label, act, on, p) { return '<label class="chk"><input type="checkbox" ' + (on ? "checked " : "") + A(act, p) + "> " + esc(label) + "</label>"; }
  function setH(t) { return '<div class="set-h" style="margin:0">' + esc(t) + "</div>"; }

  // ---------- 共用：任務詳情（右欄）----------
  function waitDays(t) { return t.approval_at ? Math.max(0, dnum(D.today) - dnum(t.approval_at)) : 0; }
  function tags(t, big) {
    return (t.approval === "pending" ? '<div class="' + (big ? "warnbar" : "tag w") + '">等你核准 · 已等 ' + waitDays(t) + " 天</div>" : "") +
      (t.handoff_state === "pending" ? '<div class="' + (big ? "infobar" : "tag i") + '">已交接給「' + esc(t.handoff_to) + "」· 待確認</div>" : "");
  }
  function noteBox(id) { return '<label class="fld">私人備註（只存在這個瀏覽器，不會送給 Claude）<textarea data-note="' + esc(id) + '" aria-label="' + esc(id) + ' 的私人備註">' + esc(NOTES[id] || "") + "</textarea></label>"; }

  // ---------- 頁面：①看板 ----------
  function nextStatus(t) { var i = SORDER.indexOf(t.status); return t.status === "done" ? "review" : SORDER[i + 1]; }
  function boardTasks() {
    return D.tasks.filter(function (t) { return (P.stage === "all" || t.stage === P.stage) && (P.owner === "all" || (P.owner === "you" ? /你/.test(t.owner || "") : /claude/i.test(t.owner || ""))); });
  }
  var BOARD = {
    head: function () { var n = boardTasks().length; return { title: "任務看板", sub: "每張卡片是一個任務。點卡片會在右邊顯示詳情；卡片進到 Review 後，要你核准才會移到完成。卡片的「交接」在右邊詳情裡，可以把任務交給同事或 Claude agent。", act: '<span class="small mute">' + n + " 張卡片 · 依" + (P.group === "stage" ? "階段" : "狀態") + '分欄</span><button class="btn pri" ' + A("newtask") + ">＋ 新任務</button>" }; },
    left: function () { return selectCtl("階段", "setStage", P.stage, [["all", "全部"]].concat(STAGES.map(function (s) { return [s, s]; }))) + selectCtl("負責人", "setOwner", P.owner, [["all", "全部"], ["you", "你"], ["claude", "Claude"]]) +
      segCtl("分組方式", "setGroup", P.group, [["status", "依狀態"], ["stage", "依階段"]]) + switchCtl("顯示進度條", "togPct", P.showPct) + switchCtl("顯示 spec 名稱", "togSpec", P.showSpec); },
    center: function () {
      var L = boardTasks(), cols = P.group === "stage" ? STAGES.map(function (s) { return { k: s, name: s, dot: "dotc-" + STAGE_CHIP[s], f: function (t) { return t.stage === s; } }; }) :
        SORDER.map(function (s) { return { k: s, name: STATUS[s], dot: "dot-" + s, f: function (t) { return t.status === s; } }; });
      return '<div class="board">' + cols.map(function (c) {
        var cards = L.filter(c.f);
        return '<section class="bcol" aria-label="' + esc(c.name) + '"><div class="ch"><span class="dot ' + c.dot + '"></span>' + esc(c.name) + '<span class="n">' + cards.length + "</span></div>" +
          (cards.map(function (t) {
            return '<button class="kcard" aria-pressed="' + (S.sel.main === t.id) + '" ' + A("selTask", ["main", t.id]) + '><div class="row"><span class="id' + (CH[t.id] ? " newdot" : "") + '">' + t.id + "</span>" + chip(t.stage, STAGE_CHIP[t.stage]) + (CH[t.id] ? '<span class="small mute">' + CH[t.id] + "</span>" : "") + pendMark(t.id) + "</div>" +
              '<div class="t">' + esc(t.title) + "</div>" + (P.showSpec && t.spec_id ? '<div class="id">spec · ' + esc(t.spec_id) + "</div>" : "") + tags(t) +
              (P.showPct ? '<div class="pg"><div class="bar' + (t.pct === 100 ? " ok" : "") + '"><i style="width:' + t.pct + '%"></i></div>' + t.pct + "%</div>" : "") +
              '<div class="ft"><b>' + esc(t.owner || "未指派") + "</b><span>" + md(t.end_date) + "</span></div></button>";
          }).join("") || '<div class="small mute" style="padding:8px">沒有符合的卡片</div>') + "</section>";
      }).join("") + "</div>";
    },
    right: function () { var t = task(S.sel.main) || D.tasks[0]; return t ? taskPane(t, "board") : '<div class="small mute">沒有任務</div>'; }
  };
  function taskPane(t, mode) {
    var h = '<div class="rt-h">' + (mode === "board" ? "選取的任務" : "選取的列") + '</div><div class="row"><span class="mono small mute">' + t.id + "</span>" + chip(t.stage, STAGE_CHIP[t.stage]) + pendMark(t.id) + "</div>" +
      '<h2 class="serif" style="font-size:18px;line-height:1.4">' + esc(t.title) + "</h2>" + tags(t, true);
    if (mode === "board") {
      h += '<div class="kv"><div>狀態</div><div>' + stChip(t.status) + "</div><div>負責</div><div>" + esc(t.owner || "—") + "</div><div>到期</div><div>" + md(t.end_date) + "</div><div>進度</div><div>" + t.pct + "%</div><div>spec</div><div class=\"mono\">" + esc(t.spec_id || "—") + "</div><div>skill</div><div class=\"mono\">" + esc(t.skill || "—") + "</div></div>";
      var op = t.approval === "pending" ? { op: "task.set", id: t.id, approval: "approved", expect: { approval: "pending" } } : { op: "task.set", id: t.id, status: nextStatus(t), expect: { status: t.status } };
      h += opBox(op) + '<div class="row"><button class="btn pri" ' + A("addop", [op, t.approval === "pending" ? "核准 " + t.id : t.id + " → " + STATUS[nextStatus(t)]]) + ">" + (t.approval === "pending" ? "核准" : "移到「" + STATUS[nextStatus(t)] + "」") + '</button><a class="btn" href="#handoff" ' + A("gohand", "task") + ">交接</a></div>";
    } else {
      var deps = (t.deps || []).join("、") || "—";
      h += '<div class="kv"><div>負責</div><div>' + esc(t.owner || "—") + "</div><div>前置</div><div>" + esc(deps) + "</div><div>開始</div><div>" + md(t.start_date) + "</div><div>結束</div><div>" + md(t.end_date) + "</div><div>工作天</div><div>" + t.workdays + "</div><div>完成</div><div>" + t.pct + "%</div></div>";
      var so = { op: "task.shift", id: t.id, days: S.shift, expect: { end_date: t.end_date } };
      h += '<div class="rt-h">順延</div>' + segCtl("天數", "setShift", S.shift, [[-1, "−1 天"], [1, "+1 天"], [3, "+3 天"]]) + opBox(so) +
        '<div class="row"><button class="btn pri" ' + A("addop", [so, t.id + " " + (S.shift > 0 ? "延後 " : "提前 ") + Math.abs(S.shift) + " 工作天"]) + '>放進指令籃</button><a class="btn" href="#handoff" ' + A("gohand", "task") + ">交接</a></div>";
    }
    return h + '<div class="row"><button class="btn sm" ' + A("taskedit", t.id) + ">編輯欄位…</button></div>" + noteBox(t.id);
  }

  // ---------- 頁面：②時程 ----------
  function tlWindow() {
    var T = D.tasks.filter(function (t) { return t.start_date && t.end_date; }), today = dnum(D.today), a, b, d;
    if (P.tlRange === "week") { d = new Date(today * 864e5).getUTCDay(); a = today - ((d + 6) % 7); b = a + 6; }
    else if (P.tlRange === "month") { var x = new Date(today * 864e5); a = Math.round(Date.UTC(x.getUTCFullYear(), x.getUTCMonth(), 1) / 864e5); b = Math.round(Date.UTC(x.getUTCFullYear(), x.getUTCMonth() + 1, 0) / 864e5); }
    else { a = Math.min.apply(null, T.map(function (t) { return dnum(t.start_date); }).concat([today])) - 1; b = Math.max.apply(null, T.map(function (t) { return dnum(t.end_date); }).concat([today])); }
    return { a: a, b: b, n: b - a + 1, today: today, T: T };
  }
  var TIMELINE = {
    head: function () { return { title: "時程：大表加 Gantt", sub: "左邊是任務大表，右邊每列一條時間條，階梯狀就是 waterfall。藍線是今天。", act: '<span class="legend"><span><i style="background:var(--accent)"></i>已完成部分</span><span><i style="background:var(--ring)"></i>尚未完成</span><span><i class="lg-done"></i>已完成任務</span></span><button class="btn pri" ' + A("newtask") + ">＋ 新任務</button>" }; },
    left: function () { return selectCtl("時間範圍", "setRange", P.tlRange, [["all", "全部"], ["week", "本週"], ["month", "本月"]]) + switchCtl("標出前置任務", "togPrereq", P.tlPrereq) + switchCtl("只看我的", "togMine", P.tlMine); },
    center: function () {
      var w = tlWindow(), N = w.n, sel = task(S.sel.timeline), pre = P.tlPrereq && sel ? (sel.deps || []) : [];
      function pc(day) { return (day - w.a) / N * 100; }
      var rows = w.T.filter(function (t) { return (!P.tlMine || /你/.test(t.owner || "")) && dnum(t.end_date) >= w.a && dnum(t.start_date) <= w.b; });
      var ticks = "";
      for (var d = w.a; d <= w.b; d += 7) if (Math.abs(d - w.today) > 3) ticks += '<span style="left:' + (pc(d) + 0.5).toFixed(2) + '%">' + dstr(d) + "</span>";
      if (w.today >= w.a && w.today <= w.b) ticks += '<span class="tdy" style="left:' + (pc(w.today) - 0.8).toFixed(2) + '%">' + dstr(w.today) + " 今天</span>";
      var grid = "repeating-linear-gradient(90deg, var(--border) 0, var(--border) 1px, transparent 1px, transparent " + (7 / N * 100).toFixed(4) + "%)";
      var h = '<div class="scrollx"><div class="tl" role="table" aria-label="任務時程"><div class="trow th" role="row"><div>ID</div><div>任務</div><div>階段</div><div>負責</div><div>前置</div><div>開始</div><div>結束</div><div>工作天</div><div>完成</div><div>交接</div><div class="gcell"><div class="gscale">' + ticks + "</div></div></div>";
      h += rows.map(function (t) {
        var s = Math.max(w.a, dnum(t.start_date)), e = Math.min(w.b, dnum(t.end_date)), done = t.pct === 100;
        return '<div class="trow" role="row" aria-selected="' + (S.sel.timeline === t.id) + '" data-row="' + t.id + '"><div class="mono">' + t.id + (CH[t.id] ? '<span class="newdot"></span>' : "") + '</div><div><button class="rowbtn" aria-pressed="' + (S.sel.timeline === t.id) + '" ' + A("selTask", ["timeline", t.id]) + ">" + esc(t.title) + "</button></div><div>" + chip(t.stage, STAGE_CHIP[t.stage]) + "</div><div>" + esc(t.owner || "—") + "</div><div>" + esc((t.deps || []).join("、") || "—") + "</div><div>" + md(t.start_date) + "</div><div>" + md(t.end_date) + "</div><div>" + t.workdays + "</div><div>" + t.pct + '%</div><div class="hoc"><a href="#handoff" ' + A("gohand", "task") + ">交接</a></div>" +
          '<div class="gcell" style="background:' + grid + '">' + '<div class="gb' + (done ? " done" : "") + (pre.indexOf(t.id) >= 0 ? " pre" : "") + '" style="left:' + pc(s).toFixed(3) + "%;width:" + ((e - s + 1) / N * 100).toFixed(3) + '%"><i style="width:' + t.pct + '%"></i></div>' +
          (w.today >= w.a && w.today <= w.b ? '<div class="today" style="left:' + pc(w.today).toFixed(3) + '%"></div>' : "") + "</div></div>";
      }).join("") + "</div></div>";
      return h + '<p class="hint">這張表的資料來自資料庫的開始日、結束日和前置任務欄位，時間條由程式算出，不用手畫。每一列最右邊的「交接」會把這個任務、它的前置任務和排程一起交給別人。</p>';
    },
    right: function () { var t = task(S.sel.timeline) || D.tasks[0]; return t ? taskPane(t, "timeline") : ""; }
  };

  // ---------- 頁面：③需求 DAG ----------
  var NW = 200, NH = 64, SEGN = 0;
  function segSvg(kind, x1, y1, x2, y2, arrow, cls, label) {                   // 每一段一個小 svg；水平段高 8、垂直段寬 8，線畫在中間
    var id = "m" + (++SEGN), L, T, W, H, ln, d, cut = arrow ? 8 : 0;
    if (kind === "h") { L = Math.min(x1, x2); T = y1 - 4; W = Math.max(Math.abs(x2 - x1), 1); H = 8; d = x2 >= x1 ? 1 : -1; ln = [x1 - L, 4, x2 - L - d * cut, 4]; }
    else { L = x1 - 4; T = Math.min(y1, y2); W = 8; H = Math.max(Math.abs(y2 - y1), 1); d = y2 >= y1 ? 1 : -1; ln = [4, y1 - T, 4, y2 - T - d * cut]; }
    return '<svg class="seg-svg ' + (cls || "") + '" style="left:' + L + "px;top:" + T + "px;width:" + W + "px;height:" + H + 'px" viewBox="0 0 ' + W + " " + H + '"' + (label ? ' role="img" aria-label="' + esc(label) + '"' : ' aria-hidden="true"') + ">" +
      (arrow ? '<defs><marker id="' + id + '" markerWidth="8" markerHeight="8" refX="0" refY="4" orient="auto" markerUnits="userSpaceOnUse"><path class="ah" d="M0 0L8 4L0 8z"/></marker></defs>' : "") +
      '<line x1="' + ln[0] + '" y1="' + ln[1] + '" x2="' + ln[2] + '" y2="' + ln[3] + '"' + (arrow ? ' marker-end="url(#' + id + ')"' : "") + "/></svg>";
  }
  function dagGraph() {
    var ver = P.dagVer, cur = D.dag.versions.filter(function (v) { return v.current; })[0], snap = ver !== "current" && D.dag.snapshots && D.dag.snapshots[ver];
    if (snap && cur && cur.tag !== ver) return { features: snap.features, edges: snap.edges, ver: ver, snap: true };
    return { features: D.dag.features, edges: D.dag.edges, ver: cur ? cur.tag : "current", snap: false };
  }
  function fgroup(s) { return s === "draft" ? "review" : s; }
  function dagCanvas(g) {
    var nd = {}, W = 0, H = 0, crit = {}, cp = D.dag.critical_path.path || [], i;
    for (i = 0; i + 1 < cp.length; i++) crit[cp[i] + ">" + cp[i + 1]] = 1;
    g.features.forEach(function (f) { nd[f.id] = f; W = Math.max(W, f.layout.x + NW + 32); H = Math.max(H, f.layout.y + NH + 40); });
    var ins = {}, outs = {}, gap = {}, svgs = "";
    g.edges.forEach(function (e) { (outs[e[0]] = outs[e[0]] || []).push(e); (ins[e[1]] = ins[e[1]] || []).push(e); });
    function port(list, e, key, byKey, top) { var L = list.slice().sort(function (a, b) { return nd[a[byKey]].layout.y - nd[b[byKey]].layout.y || (a[byKey] < b[byKey] ? -1 : 1); }); var k = L.length, idx = L.indexOf(e); return top + Math.round(NH * (idx + 1) / (k + 1)); }
    g.edges.forEach(function (e) {
      var a = nd[e[0]], b = nd[e[1]]; if (!a || !b) return;
      var xs = a.layout.x + NW, xt = b.layout.x - 1, ys = port(outs[e[0]], e, 1, 1, a.layout.y), yt = port(ins[e[1]], e, 0, 0, b.layout.y);
      var on = P.dagCrit && crit[e[0] + ">" + e[1]], dim = !P.dagStatus[fgroup(a.status)] || !P.dagStatus[fgroup(b.status)], cls = (on ? "crit " : "") + (dim ? "dim" : "");
      var lab = "從 " + a.id + " " + a.title + " 到 " + b.id + " " + b.title, key = a.layout.layer;
      if (ys === yt) svgs += segSvg("h", xs, ys, xt, yt, true, cls, lab);
      else { gap[key] = gap[key] || 0; var xv = xs + 16 + 14 * gap[key]++; svgs += segSvg("h", xs, ys, xv, ys, false, cls) + segSvg("v", xv, ys, xv, yt, false, cls) + segSvg("h", xv, yt, xt, yt, true, cls, lab); }
    });
    var xs0 = [32, 328, 624, 920], labs = ["Feature", "延伸 (Feature-N)", "整合與依賴", "下游"];
    var nodes = g.features.map(function (f) {
      var fs = FST[f.status] || [f.status, "st-todo"], on = P.dagCrit && cp.indexOf(f.id) >= 0, dim = !P.dagStatus[fgroup(f.status)];
      return '<button class="fnode ' + fs[1] + (on ? " crit" : "") + (dim ? " dim" : "") + '" style="left:' + f.layout.x + "px;top:" + f.layout.y + 'px" aria-pressed="' + (S.sel.dag === f.id) + '" ' + A("selFeat", f.id) + "><b>" + esc(f.id) + " " + esc(f.title) + "</b><span>" + fs[0] + (CH[f.id] ? " · 新" : "") + "</span></button>";
    }).join("");
    return '<div class="dagwrap"><div class="dagbox" style="width:' + Math.max(W, 1152) + "px;height:" + Math.max(H, 200) + 'px">' + svgs + nodes + xs0.map(function (x, j) { return '<span class="collab" style="left:' + x + 'px">' + labs[j] + "</span>"; }).join("") + "</div></div>";
  }
  function dagHistory() {
    var C = D.dag.commits, n = C.length, h = '<div class="hist" style="height:' + (16 + 64 * n) + 'px">';
    if (n > 1) h += '<div class="hline" style="top:' + (8 + 26 + 8) + "px;height:" + (64 * (n - 1)) + 'px"></div>';
    C.forEach(function (c, i) {
      h += '<div class="hrow" style="top:' + (8 + 64 * i) + 'px"><span class="hdot" aria-hidden="true"></span><div class="hl"><span class="hd">' + md(c.at) + '</span><span class="ht">' + esc(c.title) + (c.tag ? ' <span class="tagl">' + esc(c.tag) + "</span>" : "") + "</span>" + chip(c.who) + '<span class="hs">' + esc(c.note || c.stat) + "</span></div></div>";
    });
    return h + "</div>";
  }
  function dagStats(v) { return v.stat; }
  var DAG = {
    head: function () { return { title: "需求 DAG 與歷史圖", sub: "把需求拆成 Feature 與 Feature-N，看得到誰依賴誰；下方是需求怎麼一步步長出來的。", act: '<a class="btn pri" href="#sdd">在 SDD Session 新增需求</a>' }; },
    left: function () {
      var stat = [["done", "完成"], ["doing", "進行中"], ["review", "Review・草稿"], ["todo", "未開始"]];
      return setH("狀態篩選") + stat.map(function (s) { return chkCtl(s[1], "togDagStatus", P.dagStatus[s[0]], s[0]); }).join("") + switchCtl("標出關鍵路徑", "togCrit", P.dagCrit) +
        selectCtl("版本", "setVer", P.dagVer, [["current", "目前版本"]].concat(D.dag.versions.map(function (v) { return [v.tag, v.tag + (v.current ? "（目前）" : "")]; })));
    },
    center: function () {
      var g = dagGraph(), G = D.dag, legend = '<span class="legend"><span><i class="lg-done"></i>完成</span><span><i class="lg-doing"></i>進行中</span><span><i class="lg-review"></i>Review・草稿</span><span><i class="lg-todo"></i>未開始</span></span>';
      var h = '<section class="sec" aria-label="需求 DAG"><div class="sh"><h2>需求 DAG</h2>' + (D.sample ? chip("範例資料") : "") + chip("HEAD " + (G.head || "—")) + (G.dirty ? chip("有未 commit 的變更", "amber") : chip("已 commit", "green")) + "</div>" +
        (g.snap ? '<div class="infobar">正在看 ' + esc(g.ver) + "（唯讀）</div>" : "") +
        '<div class="row">' + legend + '<span class="sp"></span><button class="btn sm" ' + A("addfeat") + '>＋ 新 Feature</button><button class="btn sm" ' + A("autolayout") + '>自動排版</button><button class="btn sm' + (P.dagCrit ? " on" : "") + '" aria-pressed="' + P.dagCrit + '" ' + A("togCrit") + ">標出關鍵路徑</button></div>" + dagCanvas(g) +
        '<p class="hint">箭頭由 A 指向 B：B 由 A 延伸，或 B 要等 A 完成。一個節點可以有多個上游，例如 F1-3 要等三個節點。' + (P.dagCrit ? " 關鍵路徑：" + G.critical_path.path.join(" → ") + "（權重 " + G.critical_path.weight + "）" : "") + "</p></section>";
      h += '<div class="grid"><section class="sec" style="flex:3 1 420px" aria-label="歷史圖"><div class="sh"><h2>歷史圖</h2>' + chip("需求怎麼長成現在這樣") + '</div><div class="legend"><span><i style="background:var(--accent);border-radius:50%"></i>一次改動（commit）</span><span><span class="tagl">v0.1</span> 版本（tag）</span></div>' + dagHistory() + "</section>";
      h += '<section class="sec" style="flex:1 1 260px" aria-label="版本快照"><div class="sh"><h2>版本快照</h2></div>' + G.versions.map(function (v, i) {
        return '<div class="vcard' + (v.current ? " cur" : "") + '"><div class="row"><b>' + esc(v.tag) + "</b><span class=\"small mute\">" + md(v.at) + "</span>" + (v.current ? chip("目前", "terra") : "") + '</div><div class="small">' + esc(dagStats(v)) + "</div>" +
          (v.current ? "" : '<div><button class="btn sm" ' + A("restore", v.tag) + ">還原到 " + esc(v.tag) + "</button></div>") + "</div>";
      }).join("") + (G.versions.length > 1 ? '<div class="row"><button class="btn sm' + (S.cmp ? " on" : "") + '" aria-pressed="' + S.cmp + '" ' + A("togCmp") + ">比較 " + esc(G.versions[1].tag) + " ↔ " + esc(G.versions[0].tag) + "</button></div>" : "") + (S.cmp ? cmpBox() : "") +
        '<p class="hint">每次改動 DAG 都會存成一個版本，可回到任何一個時間點看需求長什麼樣子。「還原」會新增一個 commit，不改寫歷史。</p></section></div>';
      return h;
    },
    right: function () {
      var G = D.dag, g = dagGraph(), f = byId(G.features, S.sel.dag), cp = G.critical_path.path || [];
      if (!f) return '<div class="rt-h">選取的 Feature</div><div class="small mute">點圖上的節點看詳情。</div>';
      var fr = g.snap ? byId(g.features, f.id) : f;
      var up = (g.snap ? g.edges.filter(function (e) { return e[1] === f.id; }).map(function (e) { return e[0]; }) : f.up), down = (g.snap ? g.edges.filter(function (e) { return e[0] === f.id; }).map(function (e) { return e[1]; }) : f.down);
      function nm(id) { var x = byId(g.features, id) || byId(G.features, id); return x ? id + " " + x.title : id; }
      var blocked = g.snap ? [] : f.blocked_by, bl = blocked.length && f.status !== "done" ? '<div class="warnbar">' + blocked.map(function (b) { var x = byId(G.features, b); return b + " 還在 " + (FST[x.status] || [x.status])[0]; }).join("、") + "，" + f.id + " 暫時不能開始。" + (cp.indexOf(f.id) >= 0 ? "關鍵路徑：" + cp.join(" → ") + "。" : "") + "</div>" : "";
      var fo = { op: "feature.add", title: S.newFeat || "（新子需求）", parents: [f.id] };
      var h = '<div class="rt-h">選取的 Feature</div><div class="row"><h2 class="serif" style="font-size:18px;line-height:1.4">' + esc(f.id + " " + (fr ? fr.title : f.title)) + "</h2>" + fChip(fr ? fr.status : f.status) + pendMark(f.id) + "</div>" + (f.summary && !g.snap ? '<div class="sm13">' + esc(f.summary) + "</div>" : "") +
        '<div class="kv"><div>上游</div><div>' + (up.length ? up.map(function (u) { var x = byId(g.features, u); return esc(nm(u)) + " " + (x ? fChip(x.status) : ""); }).join("<br>") : "—") + "</div><div>下游</div><div>" + (down.length ? down.map(function (u) { return esc(nm(u)); }).join("<br>") : "—") + "</div>" +
        (g.snap ? "" : "<div>規格</div><div class=\"mono\">" + esc(f.spec_id || "—") + (f.tasks.length ? " · 任務 " + f.tasks.join("、") : "") + "</div><div>決定</div><div>已決定 " + f.decided_n + " · 未決 " + f.open_n + "</div>") + "</div>" + bl;
      if (g.snap) return h + '<div class="small mute">正在看舊版（唯讀）。切回「目前版本」才能操作。</div>';
      h += '<label class="fld">子需求標題<input type="text" data-bind="newFeat" value="' + esc(S.newFeat) + '" placeholder="例如：重送策略"></label>' + opBox(fo) +
        '<div class="row"><button class="btn pri" ' + A("extend", f.id) + ">＋ 延伸子需求</button><a class=\"btn\" href=\"#sdd\">在 SDD Session 打開</a><a class=\"btn\" href=\"#handoff\" " + A("gohand", "task") + ">交接</a></div>" +
        '<div class="row"><button class="btn sm" ' + A("featstatus", f.id) + ">改狀態</button><button class=\"btn sm\" " + A("link", f.id) + ">＋上游依賴</button><button class=\"btn sm\" " + A("sddstart", f.id) + ">開 SDD 訪談</button><button class=\"btn sm\" " + A("featrm", f.id) + ">刪除</button></div>";
      return h + noteBox(f.id);
    }
  };
  function cmpBox() {
    var V = D.dag.versions, a = D.dag.snapshots[V[1].tag], b = D.dag.snapshots[V[0].tag];
    if (!a || !b) return "";
    var ia = {}, ib = {}; a.features.forEach(function (f) { ia[f.id] = 1; }); b.features.forEach(function (f) { ib[f.id] = 1; });
    var add = b.features.filter(function (f) { return !ia[f.id]; }).map(function (f) { return f.id; }), del = a.features.filter(function (f) { return !ib[f.id]; }).map(function (f) { return f.id; });
    var ea = {}, eb = {}; a.edges.forEach(function (e) { ea[e.join(">")] = 1; }); b.edges.forEach(function (e) { eb[e.join(">")] = 1; });
    var eadd = Object.keys(eb).filter(function (k) { return !ea[k]; }), edel = Object.keys(ea).filter(function (k) { return !eb[k]; });
    return '<div class="inner small"><b>' + esc(V[1].tag) + " → " + esc(V[0].tag) + "</b><br>新增節點：" + (add.join("、") || "無") + "<br>移除節點：" + (del.join("、") || "無") + "<br>新增依賴：" + (eadd.join("、") || "無") + "<br>移除依賴：" + (edel.join("、") || "無") + "</div>";
  }

  // ---------- 頁面：④SDD ----------
  var SDD = {
    head: function () { var c = D.sdd.current; return { title: "SDD Session", sub: "先選要注入的技能，再和 Claude 一問一答把需求問清楚；整理好的需求會直接對應到 DAG 的節點。", act: c ? '<button class="btn pri" ' + A("addop", [{ op: "sdd.finish", session: c.id }, "結束訪談 " + c.id]) + ">結束並寫入 DAG</button>" : "" }; },
    left: function () {
      var c = D.sdd.current; if (!c) return '<div class="small mute">目前沒有進行中的訪談。</div>';
      var desc = { "grill-me": "一次只問一題，追問到需求沒有模糊地帶為止。", "ryan-coding-skills": "把訪談結果寫成 plan.md，再接系統設計與開發。", "plan-system-design": "設計階段才用：深模組、Outbox、冪等等情境對照。", "elephant-goldfish-doc-reviewer": "規格寫完後，用全新 context 的審查員挑問題。", "code-sanity-security-check": "驗證階段才用：需求涵蓋率與 security review。" };
      return setH("注入技能") + '<div class="hint">選好的技能會在這個 session 開始時載入，依階段自動輪流啟用。</div>' + c.skills.map(function (s) {
        return '<div class="skillcard"><div class="row"><span class="n">' + esc(s.skill) + "</span>" + chip(s.injected ? "已注入" : "未注入", s.injected ? "green" : "gray") + '</div><div class="small mute">' + esc(s.phase || "") + '</div><div class="d">' + esc(desc[s.skill] || "") + '</div><button class="btn sm" ' + A("addop", [{ op: "sdd.skill", session: c.id, skill: s.skill, injected: s.injected ? 0 : 1 }, (s.injected ? "移除 " : "注入 ") + s.skill]) + ">" + (s.injected ? "移除" : "注入") + "</button></div>";
      }).join("") + '<button class="btn sm" ' + A("skilllib") + ">＋ 從技能庫加入</button>" +
        '<div class="settings" style="margin-top:4px">' + setH("帶入上下文") + '<div class="col sm13"><div>DAG ' + chip("上游", "blue") + " " + esc(c.upstream.join("、") || "—") + "</div><div>規格 " + chip("規格", "blue") + " <span class=\"mono small\">" + esc(c.specs.join(" · ") || "—") + "</span></div><div>參考 " + chip("參考", "blue") + " 公司 infra reference（系統架構頁）</div>" + (c.domain ? "<div>知識 " + chip("domain", "blue") + " " + esc(c.domain) + "</div>" : "") + "</div></div>";
    },
    center: function () {
      var c = D.sdd.current; if (!c) return '<section class="sec"><div class="empty">目前沒有進行中的訪談。到「需求 DAG」選一個需求，按「開 SDD 訪談」。</div></section>';
      var si = D.sdd.stages.indexOf(c.stage), SN = { requirement: "需求", spec: "規格", design: "設計", tasks: "任務", impl: "實作", verify: "驗證" };
      var h = '<section class="sec" aria-label="Session 資訊"><div class="row"><span>綁定需求 <b class="mono">' + esc(c.feature_id) + "</b> " + esc(c.feature ? c.feature.title : "") + (c.task ? " · 任務 <b class=\"mono\">" + esc(c.task.id) + "</b>" : "") + "</span><span>工作資料夾 <b class=\"mono\">" + esc(c.workdir || "—") + "</b></span><span>執行位置：" + (c.runner === "cowork" ? "Cowork" : esc(c.runner)) + "</span><span>Session <b class=\"mono\">" + esc(c.id) + "</b></span>" + chip(c.status === "active" ? "進行中" : c.status, c.status === "active" ? "blue" : "gray") + '<span class="sp"></span><a href="#handoff" ' + A("gohand", "task") + ">交接這個 session</a></div></section>";
      h += '<section class="sec" aria-label="Session 對話"><div class="sh"><h2>Session 對話</h2>' + chip((SN[c.stage] || c.stage) + "階段 · " + c.answered + " / " + c.q_total + " 題已確認", "blue") + "</div>";
      h += '<div class="stages" aria-label="階段">' + D.sdd.stages.map(function (s, i) { return (i ? "<i>›</i>" : "") + "<span" + (i === si ? ' class="cur" aria-current="step"' : "") + ">" + (SN[s] || s) + "</span>"; }).join("") + (si < D.sdd.stages.length - 1 ? '<button class="btn sm" ' + A("addop", [{ op: "sdd.stage", session: c.id, stage: D.sdd.stages[si + 1] }, "階段 → " + SN[D.sdd.stages[si + 1]]]) + ">進到下一階段</button>" : "") + "</div>";
      var open = null;
      c.questions.forEach(function (q) {
        h += '<div class="bubble"><div class="row">' + chip("Claude") + chip(q.skill, "green") + '<span class="small mute">第 ' + q.seq + " 題 / 共 " + c.q_total + " 題</span></div><div>" + esc(q.question) + "</div>" +
          (q.status === "open" ? '<div class="opts">' + (q.options || []).map(function (o) { return '<button class="btn sm" ' + A("pickopt", o) + ">" + esc(o) + "</button>"; }).join("") + "</div>" : "") + "</div>";
        if (q.status === "answered") h += '<div class="bubble me"><div class="small mute">你</div><div>' + esc(q.answer) + "</div></div>";
        if (q.status === "skipped") h += '<div class="bubble me"><div class="small mute">你略過了這題</div></div>';
        if (q.status === "open" && !open) open = q;
      });
      h += '<div class="row"><label class="sr-only" for="sddans">你的回答</label><input id="sddans" type="text" style="flex:1 1 240px" data-bind="sddAns" value="' + esc(S.sddAns) + '" placeholder="輸入你的回答，或按上面的選項"' + (open ? "" : " disabled") + '><button class="btn pri" ' + A("sddsend", open ? [c.id, open.seq] : null) + (open ? "" : " disabled") + ">送出</button><button class=\"btn\" " + A("sddskip", open ? [c.id, open.seq] : null) + (open ? "" : " disabled") + ">跳過這題</button><button class=\"btn sm\" " + A("askq", c.id) + ">＋ 新問題</button></div>" +
        '<div class="hint">平常的一問一答在 Cowork 聊天進行；這裡按「送出」只是把回答放進指令籃（sdd.answer）。</div></section>';
      return h;
    },
    right: function () {
      var c = D.sdd.current; if (!c) return "";
      var goal = c.items.filter(function (i) { return i.kind === "goal"; }), dec = c.items.filter(function (i) { return i.kind === "decision"; }), op = c.items.filter(function (i) { return i.kind === "open"; });
      var pv = c.preview, accepted = c.proposals.filter(function (p) { return p.status === "accepted"; }).length;
      var h = '<div class="rt-sec"><div class="row"><h2>需求整理</h2>' + chip("即時更新", "green") + "</div>" + (goal.length ? '<div class="sm13"><b>目標</b>：' + esc(goal[0].text) + "</div>" : "") +
        '<div class="sm13"><b>已決定 (' + dec.length + ')</b></div>' + (dec.map(function (i) { return '<div class="ck ok">' + esc(i.text) + "</div>"; }).join("") || '<div class="hint">還沒有</div>') +
        '<div class="sm13"><b>還沒問清楚 (' + op.length + ')</b></div>' + (op.map(function (i) { return '<div class="ck">' + esc(i.text) + "</div>"; }).join("") || '<div class="hint">都問清楚了</div>') + "</div>";
      h += '<div class="rt-sec"><h2>拆成子需求，寫進 DAG</h2><div class="tree"><div class="mono small"><b>' + esc(c.feature_id) + "</b> " + esc(c.feature ? c.feature.title : "") + '</div><div class="ch">' + (c.proposals.map(function (p) {
        return '<div><span class="mono small"><b>' + esc(p.temp_id) + "</b></span> " + esc(p.title) + " " + chip(p.status === "proposed" ? "新" : p.status === "accepted" ? "已採用" : "不要", p.status === "accepted" ? "green" : p.status === "rejected" ? "pink" : "blue") +
          (p.status === "proposed" ? '<div class="row" style="margin-top:4px"><button class="btn sm" ' + A("addop", [{ op: "sdd.proposal", session: c.id, temp_id: p.temp_id, decision: "accept" }, "採用 " + p.temp_id]) + ">採用</button><button class=\"btn sm\" " + A("addop", [{ op: "sdd.proposal", session: c.id, temp_id: p.temp_id, decision: "reject" }, "不要 " + p.temp_id]) + ">不要</button></div>" : "") + "</div>";
      }).join("") || '<div class="hint">還沒有提案</div>') + "</div></div>" +
        '<div class="small mute">預覽（記憶體內計算，不寫入）：已採用的提案會新增 ' + pv.diff.nodes_added.length + " 個節點、" + pv.diff.edges_added.length + " 條依賴" + (pv.cycle && pv.cycle.length ? "；⚠ 會形成循環：" + esc(pv.cycle.join("→")) : "") + "（目前已採用 " + accepted + " 個）</div>" +
        '<div class="row"><a class="btn" href="#dag">預覽 DAG 變化</a><button class="btn pri" ' + A("addop", [{ op: "sdd.finish", session: c.id }, "結束訪談 " + c.id]) + ">寫入 DAG</button></div><div class=\"hint\">寫入後 DAG 會多一個版本，歷史圖上看得到這次是哪個 session 加的。</div></div>";
      h += '<div class="rt-sec"><h2>產出檔案</h2><div class="row"><span class="mono small">plan.md</span>' + chip("草稿", "amber") + '<span class="hint">每答一題更新</span></div>' + (c.specs.length ? c.specs.map(function (s) { return '<div class="row"><span class="mono small">openspec/' + esc(s) + "/spec.md</span>" + chip("草稿", "amber") + "</div>"; }).join("") : "") +
        '<div class="row"><button class="btn sm' + (S.planPrev ? " on" : "") + '" aria-pressed="' + S.planPrev + '" ' + A("togPlan") + ">預覽 plan.md</button><button class=\"btn sm\" " + A("addop", [{ op: "sdd.stage", session: c.id, stage: "spec" }, "進入規格階段"]) + ">進入規格階段</button></div>" + (S.planPrev ? '<pre class="code" style="max-height:260px;overflow:auto">' + esc(c.plan_preview || "（還沒有內容）") + "</pre>" : "") + "</div>";
      return '<div class="rt-h">需求整理</div>' + h;
    }
  };

  // ---------- Coding Factory：進度圖與 Requirement Clarification ----------
  var FD = D.factory || { meta: { steps: [], skill_catalog: [] }, requirements: [] }, FM = FD.meta;
  var CFS = { todo: ["尚未完成", "gray"], doing: ["進行中", "blue"], done: ["已完成", "green"], stale: ["需重做", "amber"] };
  var CHAT = {
    1: ["開始 Step 1", "需求是：（直接貼上你的需求）"],
    2: ["開始 Step 2", "Q1 答：…", "跳過 Q2", "Step 2 完成"],
    3: ["開始 Step 3", "用 /set-acceptance-criteria 幫我產生驗收標準", "AC-3 確認　／　AC-4 丟棄　／　確認全部驗收標準", "Step 3 完成"],
    4: ["開始 Step 4", "整合需求、grill 結果和驗收標準，寫成 spec", "把 spec 的第 2 節改成…"],
    5: ["開始 Step 5", "請 review 目前的 spec", "建議 2 採納　／　建議 3 略過", "Step 5 完成"],
    6: ["開始 Step 6", "用最新的 spec 產生 Final Spec", "Approve Final Spec"],
    7: ["產生 Feature Map 和 Architecture", "把 feature F1-2 改成…", "Approve 設計"],
    8: ["展開 Job Card 和 Timeline", "T-103 延後 2 天", "Step 8 完成"]
  };
  var TABLES = { 1: "cf_steps（文件 hash）", 2: "cf_qa", 3: "cf_criteria", 4: "cf_steps（文件 hash、版本）", 5: "cf_reviews", 6: "cf_steps、specs", 7: "features、feature_edges、arch_*、cf_links", 8: "tasks、task_deps、feature_tasks、cf_links" };
  var SHORT = { "Architecture ＋ Feature Map": "Arch ＋ Map", "Acceptance Criteria": "Acceptance", "Job Card ＋ Timeline": "Jobs ＋ Timeline", "需求輸入": "Requirement" };
  function curReq() { var rs = FD.requirements; return byId(rs, P.req) || rs[0] || null; }
  function stepOf(r, n) { return r.steps[n - 1]; }
  function fkey(r, n) { return r.id + "_" + n; }
  function opStep(o) {
    var m = /^factory\.(qa|ac|review|map|arch|jobs)\./.exec(o.op || ""); if (m) return { qa: 2, ac: 3, review: 5, map: 7, arch: 7, jobs: 8 }[m[1]];
    if (o.op === "factory.approve") return o.gate === "spec" ? 6 : 7;
    return o.step ? +o.step : 0;
  }
  function pendCount(r, n) { return B.ops().filter(function (o) { return o.req === r.id && opStep(o) === n; }).length; }
  function approvals() { return FD.requirements.filter(function (r) { return (stepOf(r, 6).status === "doing" && stepOf(r, 6).hash) || (stepOf(r, 7).status === "doing" && r.features.length && r.diagrams.length); }).length; }

  function stepperHtml() {
    var r = curReq(); if (!r || !FM.steps.length) return "";
    var cur = stepOf(r, r.current), ck = CFS[cur.status];
    return '<nav class="fstep' + (route() === "req" ? " sticky" : "") + '" aria-label="Coding Factory 進度"><div class="fs-h"><b class="mono">' + esc(r.id) + '</b><span class="fs-t">' + esc(r.title) + "</span>" +
      chip(r.done_n + " / 8 完成", r.done_n === 8 ? "green" : "blue") + '<span class="sp"></span><span class="small mute" role="status">目前 Step ' + cur.n + " · " + esc(cur.title) + " · " + ck[0] + "</span></div>" +
      '<ol class="fs-track">' + r.steps.map(function (s) {
        var on = s.n === r.current, pend = pendCount(r, s.n);
        return '<li class="fs-n fs-' + s.status + (on ? " cur" : "") + '"' + (on ? ' aria-current="step"' : "") + '><a href="#req" ' + A("gostep", s.n) + ' aria-label="Step ' + s.n + " " + esc(s.title) + "，" + CFS[s.status][0] + '"><span class="fs-dot">' + (s.status === "done" ? "✓" : s.n) +
          '</span><span class="fs-lb"><b>Step ' + s.n + "</b><span>" + esc(SHORT[s.title] || s.title) + "</span></span>" + (pend ? '<span class="fs-pend" aria-label="' + pend + ' 個待送出">' + pend + "</span>" : "") + "</a></li>";
      }).join("") + "</ol></nav>";
  }

  function fskills(r, n) { var k = fkey(r, n); return S.fr.sk[k] || stepOf(r, n).skills; }
  function skillBox(r, n) {
    var s = stepOf(r, n), k = fkey(r, n), open = S.fr.open[k], cur = fskills(r, n), changed = JSON.stringify(cur) !== JSON.stringify(s.skills);
    var h = '<div class="fsk"><span class="small mute">技能</span>' + (s.skills.length ? s.skills.map(function (x) { return chip(x, "purple"); }).join(" ") : '<span class="small mute">未選</span>') +
      '<button class="btn sm" aria-expanded="' + !!open + '" ' + A("fskopen", [r.id, n]) + ">技能設定</button></div>";
    if (open) {
      h += '<div class="fsklist" role="group" aria-label="Step ' + n + ' 技能">' + FM.skill_catalog.map(function (c) {
        return '<label class="chk"><input type="checkbox" ' + (cur.indexOf(c.name) >= 0 ? "checked " : "") + A("fsktog", [r.id, n, c.name]) + '> <span><b class="mono sm13">' + esc(c.label) + '</b> <span class="small mute">' + esc(c.desc) + "</span></span></label>";
      }).join("") + '<div class="row"><button class="btn sm pri" ' + (changed ? "" : 'disabled aria-disabled="true" ') + A("fsksave", [r.id, n]) + ">放進指令籃：套用技能設定</button>" + (changed ? '<span class="small mute">還沒套用</span>' : "") + "</div></div>";
    }
    return h;
  }
  function editable(r, n) { var s = stepOf(r, n); return s.status === "doing" || (n === 4 && stepOf(r, 5).status === "doing"); }
  function actions(r, n, extra) {
    var s = stepOf(r, n), h = '<div class="row">';
    if (s.status === "doing" || (n === 4 && editable(r, 4))) h += (extra || "");
    if (s.status === "doing" && n !== 6 && n !== 7) h += '<span class="sp"></span><button class="btn pri" ' + A("fdone", [r.id, n]) + ">完成 Step " + n + "</button>";
    if (s.status === "done" || s.status === "stale") h += '<span class="sp"></span><button class="btn" ' + A("freopen", [r.id, n]) + ">" + (s.status === "stale" ? "重新開啟（上游有變，需重做）" : "重新開啟 Step " + n) + "</button>";
    return h + "</div>";
  }
  function runBtn(r, n, label) { return stepOf(r, n).status === "doing" ? '<button class="btn" ' + A("frun", [r.id, n, label]) + ">請 Claude：" + esc(label) + "</button>" : ""; }
  function docEditor(r, n, ph) {
    var s = stepOf(r, n), key = fkey(r, n), txt = S.fr.e[key] != null ? S.fr.e[key] : (r.docs[n] || "");
    if (!editable(r, n)) return r.docs[n] ? '<pre class="fdoc">' + esc(r.docs[n]) + "</pre>" : '<div class="hint">還沒有內容</div>';
    return '<textarea rows="10" data-bind="fr.e.' + key + '" aria-label="Step ' + n + ' 內容" placeholder="' + esc(ph) + '">' + esc(txt) + "</textarea>" +
      '<div class="row"><button class="btn pri" ' + A("fsave", [r.id, n]) + ">放進指令籃：存入 Step " + n + " 文件</button><span class=\"small mute\">" + (s.hash ? "目前 v" + s.version + " · " + esc(s.hash) : "還沒存過") + "</span></div>";
  }

  var FBODY = {
    1: function (r, s) { return docEditor(r, 1, "把你的需求寫在這裡（目標、背景、限制都可以）；也可以直接在左側聊天室貼給 Claude。") + actions(r, 1); },
    2: function (r, s) {
      var h = "", ed = s.status === "doing", ans = r.qa.filter(function (q) { return q.status === "answered"; }).length;
      h += '<div class="row">' + chip("已回答 " + ans + " / " + r.qa.length, ans && ans === r.qa.length ? "green" : "blue") + "</div>";
      h += r.qa.map(function (q) {
        var key = r.id + "_" + q.seq, v = S.fr.a[key] != null ? S.fr.a[key] : (q.answer || "");
        return '<div class="inner sm13"><div class="row"><b>Q' + q.seq + "</b>" + chip(q.status === "answered" ? "已回答" : q.status === "skipped" ? "略過" : "待回答", q.status === "answered" ? "green" : q.status === "skipped" ? "gray" : "amber") + "</div><div>" + esc(q.question) + "</div>" +
          (q.recommend ? '<div class="small mute">Claude 建議：' + esc(q.recommend) + "</div>" : "") +
          (ed ? ((q.options || []).length ? '<div class="row">' + q.options.map(function (o) { return '<button class="btn sm" ' + A("fqapick", [r.id, q.seq, o]) + ">" + esc(o) + "</button>"; }).join("") + "</div>" : "") +
            '<div class="row"><input type="text" style="flex:1 1 220px" data-bind="fr.a.' + key + '" value="' + esc(v) + '" aria-label="Q' + q.seq + ' 的答案" placeholder="輸入答案"><button class="btn sm pri" ' + A("fqaans", [r.id, q.seq]) + ">放進指令籃：送出答案</button>" +
            (q.status === "open" ? '<button class="btn sm" ' + A("fqaskip", [r.id, q.seq]) + ">略過</button>" : "") + "</div>" : (q.status === "answered" ? "<div>答：" + esc(q.answer) + "</div>" : "")) + "</div>";
      }).join("") || '<div class="hint">還沒有問題。Claude 會依 grill-me 一次問一題，也可以自己新增問題。</div>';
      return h + actions(r, 2, '<button class="btn" ' + A("fqaask", r.id) + ">新增問題</button>" + runBtn(r, 2, "問下一題"));
    },
    3: function (r, s) {
      var ed = s.status === "doing", live = r.criteria.filter(function (c) { return c.status !== "dropped"; }), conf = live.filter(function (c) { return c.status === "confirmed"; }).length, mx = FM.max_criteria || 20;
      var h = '<div class="row">' + chip("已確認 " + conf + " / " + live.length, live.length && conf === live.length ? "green" : "blue") + chip("上限 " + mx + " 條", "gray") + '<span class="small mute">用 /set-acceptance-criteria 產生的 feature list</span></div>';
      [["functional", "功能面"], ["system", "系統面"]].forEach(function (kd) {
        var items = r.criteria.filter(function (c) { return c.kind === kd[0]; });
        h += '<div class="fgrp"><div class="set-h" style="margin:8px 0 0">' + kd[1] + " (" + items.filter(function (c) { return c.status !== "dropped"; }).length + ")</div>" + (items.map(function (c) {
          return '<div class="li' + (c.status === "dropped" ? " fdrop" : "") + '"><b class="mono sm13">' + esc(c.id) + '</b><div style="flex:1" class="sm13">' + esc(c.text) + "</div>" + chip(c.status === "confirmed" ? "已確認" : c.status === "dropped" ? "已丟棄" : "待確認", c.status === "confirmed" ? "green" : c.status === "dropped" ? "gray" : "amber") +
            (ed ? (c.status === "proposed" ? '<button class="btn sm" ' + A("facset", [r.id, c.id, "confirmed", c.status]) + ">確認</button>" : "") +
              (c.status !== "dropped" ? '<button class="btn sm" ' + A("facedit", [r.id, c.id]) + '>改</button><button class="btn sm" ' + A("facset", [r.id, c.id, "dropped", c.status]) + ">丟棄</button>" : '<button class="btn sm" ' + A("facset", [r.id, c.id, "proposed", c.status]) + ">還原</button>") : "") + "</div>";
        }).join("") || '<div class="hint">（無）</div>') + "</div>";
      });
      return h + actions(r, 3, '<button class="btn" ' + A("facnew", r.id) + ">新增驗收標準</button>" + (live.length - conf > 0 ? '<button class="btn" ' + A("facconfirm", r.id) + ">全部確認</button>" : "") + runBtn(r, 3, "用 /set-acceptance-criteria 產生"));
    },
    4: function (r, s) {
      var ans = r.qa.filter(function (q) { return q.status === "answered"; }).length, live = r.criteria.filter(function (c) { return c.status !== "dropped"; }).length;
      return '<div class="row small mute">整合的素材：' + chip("需求 " + (r.docs[1] ? "✓" : "—"), r.docs[1] ? "green" : "gray") + chip("Grill " + ans + " 題", "blue") + chip("驗收標準 " + live + " 條", "blue") + "</div>" +
        docEditor(r, 4, "整合需求、grill 結果、驗收標準的 spec。通常由 Claude 寫好，你可以在這裡直接改。") + actions(r, 4, runBtn(r, 4, "整合並寫成 spec"));
    },
    5: function (r, s) {
      var ed = s.status === "doing", rounds = [], h = "", spec = stepOf(r, 4);
      r.reviews.forEach(function (x) { if (rounds.indexOf(x.round) < 0) rounds.push(x.round); });
      h += '<div class="row">' + chip("審的是 Spec v" + spec.version, "gray") + chip(rounds.length ? "第 " + r.round + " 輪" : "還沒跑 review", "blue") + chip("待處理 " + r.reviews.filter(function (x) { return x.status === "open" || x.status === "adopted"; }).length, "amber") + "</div>";
      var SEV = { must: ["必改", "terra"], should: ["建議", "blue"], nit: ["小事", "gray"] }, RS = { open: ["待處理", "amber"], adopted: ["已採納，待寫進 spec", "blue"], applied: ["已寫進 spec", "green"], dismissed: ["略過", "gray"] };
      rounds.forEach(function (rd) {
        h += '<div class="set-h" style="margin:8px 0 0">第 ' + rd + " 輪</div>" + r.reviews.filter(function (x) { return x.round === rd; }).map(function (x) {
          return '<div class="li"><b class="mono sm13">#' + x.id + "</b>" + chip(SEV[x.severity][0], SEV[x.severity][1]) + '<div style="flex:1" class="sm13">' + esc(x.body) + (x.source_skill ? ' <span class="small mute">· ' + esc(x.source_skill) + "</span>" : "") + "</div>" + chip(RS[x.status][0], RS[x.status][1]) +
            (ed && x.status === "open" ? '<button class="btn sm" ' + A("frvset", [r.id, x.id, "adopted", x.status]) + '>採納</button><button class="btn sm" ' + A("frvset", [r.id, x.id, "dismissed", x.status]) + ">略過</button>" : "") +
            (ed && x.status === "dismissed" ? '<button class="btn sm" ' + A("frvset", [r.id, x.id, "open", x.status]) + ">改回待處理</button>" : "") + "</div>";
        }).join("");
      });
      if (!rounds.length) h += '<div class="hint">還沒有建議。請 Claude 用 elephant-goldfish-doc-reviewer 審一輪；採納的建議由 Claude 改進 spec，再審下一輪，直到沒有待處理的建議。</div>';
      return h + (r.docs[4] ? '<details><summary class="small">看目前的 Spec（v' + spec.version + "）</summary><pre class=\"fdoc\">" + esc(r.docs[4]) + "</pre></details>" : "") +
        actions(r, 5, '<button class="btn" ' + A("frvnew", r.id) + ">新增建議</button>" + runBtn(r, 5, r.round ? "跑下一輪 review" : "跑第一輪 review"));
    },
    6: function (r, s) {
      var h = docEditor(r, 6, "最後一版 Spec。按「用最新的 Spec 產生」，或直接貼全文。"), ready = s.status === "doing" && s.hash;
      h += '<div class="row">' + (s.status === "doing" ? '<button class="btn" ' + A("ffinal", r.id) + ">用最新的 Spec 產生 Final</button>" + runBtn(r, 6, "整理最後一版") : "") + '<span class="sp"></span>';
      if (s.status === "done") h += chip("已 Approve · Feature Map 已輸出", "green") + '<a class="btn" href="#dag">看 Feature Map →</a><button class="btn" ' + A("freopen", [r.id, 6]) + ">重新開啟</button>";
      else if (s.status === "stale") h += '<button class="btn" ' + A("freopen", [r.id, 6]) + ">重新開啟（上游有變，需重做）</button>";
      else h += '<button class="btn pri" ' + (ready ? "" : 'disabled aria-disabled="true" ') + A("fapprove", [r.id, "spec"]) + ">Approve → 輸出到 Feature Map</button>";
      return h + "</div>" + (s.status === "doing" && !s.hash ? '<div class="hint">先存入 Final Spec 才能 Approve。</div>' : "");
    },
    7: function (r, s) {
      var cov = {}, live = r.criteria.filter(function (c) { return c.status !== "dropped"; });
      r.features.forEach(function (f) { (f.ac || []).forEach(function (a) { cov[a] = 1; }); });
      var h = '<div class="grid"><div><div class="set-h" style="margin:0 0 6px">Feature Map（' + r.features.length + " 個）</div>" + (r.features.map(function (f) {
        return '<div class="li"><b class="mono sm13">' + esc(f.id) + '</b><div style="flex:1" class="sm13">' + esc(f.title) + (f.up.length ? ' <span class="small mute">← ' + esc(f.up.join("、")) + "</span>" : "") + "</div>" + (f.ac || []).map(function (a) { return chip(a, "gray"); }).join(" ") + "</div>";
      }).join("") || '<div class="hint">還沒有 Feature Map</div>') + '</div><div><div class="set-h" style="margin:0 0 6px">Architecture（' + r.diagrams.length + " 張）</div>" + (r.diagrams.map(function (d) {
        return '<div class="li"><b class="mono sm13">' + esc(d.id) + '</b><div style="flex:1" class="sm13">' + esc(d.title) + '<div class="small mute">' + d.nodes + " 個方塊 · " + d.edges + " 條箭頭" + (d.skill ? " · " + esc(d.skill) : "") + "</div></div></div>";
      }).join("") || '<div class="hint">還沒有架構圖</div>') + "</div></div>";
      h += '<div class="row">' + chip("驗收標準涵蓋 " + live.filter(function (c) { return cov[c.id]; }).length + " / " + live.length, live.length && live.every(function (c) { return cov[c.id]; }) ? "green" : "amber") + (r.features.length ? '<a href="#dag">看 DAG</a>' : "") + (r.diagrams.length ? '<a href="#arch">看系統架構</a>' : "") + "</div>";
      var ready = s.status === "doing" && r.features.length && r.diagrams.length;
      h += '<div class="row">' + (s.status === "doing" ? runBtn(r, 7, "產生 Feature Map 與 Architecture") : "") + '<span class="sp"></span>';
      if (s.status === "done") h += chip("已 Approve · Job Card 已展開", "green") + '<button class="btn" ' + A("freopen", [r.id, 7]) + ">重新開啟</button>";
      else if (s.status === "stale") h += '<button class="btn" ' + A("freopen", [r.id, 7]) + ">重新開啟（上游有變，需重做）</button>";
      else if (s.status === "doing") h += '<button class="btn pri" ' + (ready ? "" : 'disabled aria-disabled="true" ') + A("fapprove", [r.id, "design"]) + ">Approve → 展開 Job Card 與 Timeline</button>";
      return h + "</div>" + (s.status === "doing" && !ready ? '<div class="hint">Feature Map 與 Architecture 都有了才能 Approve。</div>' : "");
    },
    8: function (r, s) {
      var jobs = r.jobs, h = "";
      if (jobs.length) {
        var a = Math.min.apply(null, jobs.map(function (j) { return dnum(j.start_date); })), b = Math.max.apply(null, jobs.map(function (j) { return dnum(j.end_date); })), span = b - a + 1;
        h += '<div class="fgantt" role="table" aria-label="Job Card 時程">' + jobs.map(function (j) {
          return '<div class="fg-row" role="row"><span class="mono">' + esc(j.id) + '</span><span class="fg-t">' + esc(j.title) + '<span class="small mute"> · ' + esc(j.stage) + (j.skill ? " · " + esc(j.skill) : "") + (j.deps.length ? " · 前置 " + esc(j.deps.join("、")) : "") + '</span></span><span class="fg-track"><i class="fg-bar" style="left:' + ((dnum(j.start_date) - a) / span * 100).toFixed(2) + "%;width:" + ((dnum(j.end_date) - dnum(j.start_date) + 1) / span * 100).toFixed(2) + '%"></i></span><span class="small mute">' + md(j.start_date) + "–" + md(j.end_date) + "</span></div>";
        }).join("") + "</div>";
        h += '<div class="row">' + chip(jobs.length + " 張 Job Card", "blue") + '<a href="#main">看板</a><a href="#timeline">時程</a></div>';
      } else h += '<div class="hint">還沒有 Job Card。Approve 之後，Claude 會依 Feature Map 與 Architecture 展開成 Job Card（含 skill、前置、工作天），並排出 Timeline。</div>';
      return h + actions(r, 8, runBtn(r, 8, jobs.length ? "重新展開 Job Card" : "展開 Job Card 與 Timeline"));
    }
  };

  function fbox(r, m) {
    var s = stepOf(r, m.n), st = s.status, ck = CFS[st], prev = m.n > 1 ? stepOf(r, m.n - 1) : null, pend = pendCount(r, m.n);
    var collapsed = P.fcollapse && st === "done" && S.fsel !== m.n;
    var h = '<section class="sec fbox fb-' + st + (S.fsel === m.n ? " sel" : "") + '" id="fbox-' + m.n + '" aria-label="Step ' + m.n + " " + esc(m.title) + '"><div class="sh"><h2><span class="num">' + m.n + "</span>" + esc(m.title) + "</h2>" + chip(ck[0], ck[1]) +
      (s.version ? chip("v" + s.version, "gray") : "") + (pend ? ' <span class="chip pendmark">待送出 ' + pend + "</span>" : "") + '<span class="sp"></span><button class="btn sm" ' + A("selstep", m.n) + ' aria-label="Step ' + m.n + ' 說明">說明</button></div>';
    if (st === "todo") {
      var blocked = prev && prev.status !== "done" && m.n !== 7;
      h += '<div class="inner mute">尚未完成。' + (blocked ? "要先完成 Step " + (m.n - 1) + "。" : (m.n === 7 ? "Step 6 按下 Approve 之後會自動開始。" : "在左側聊天室說「開始 Step " + m.n + "」，或按下面的按鈕放進指令籃再貼過去。")) + "</div>" + skillBox(r, m.n);
      if (m.n !== 7) h += '<div class="row"><button class="btn pri" ' + (blocked ? 'disabled aria-disabled="true" ' : "") + A("fstart", [r.id, m.n]) + ">放進指令籃：開始 Step " + m.n + "</button></div>";
    } else if (collapsed) {
      h += '<div class="small mute">已收合。' + (r.docs[m.n] ? "文件 " + esc(s.path) : "") + '<button class="btn sm" ' + A("selstep", m.n) + ">展開</button></div>";
    } else h += skillBox(r, m.n) + FBODY[m.n](r, s);
    return h + '<div class="hint fhint">兩種改法：① 在這裡改 → 右上「指令籃」→ 複製貼到左側聊天室　② 直接在聊天室說：「' + esc(CHAT[m.n][0]) + "」。兩種都會寫進 " + esc(D.db_name) + "。</div></section>";
  }

  (function () { var r0 = curReq(); if (r0 && r0.current > 1) S.scrollTo = r0.current; })();      // 打開時直接捲到目前這一步
  var REQ = {
    head: function () { return { title: "Requirement Clarification", sub: "把一個需求依序走完 8 個步驟，每個步驟一個方塊；一開始都是「尚未完成」，在左側聊天室說要開始哪一步。", act: '<button class="btn sm" ' + A("newreq") + ">新增需求</button>" }; },
    left: function () {
      var rs = FD.requirements;
      return (rs.length > 1 ? selectCtl("需求", "setReq", (curReq() || {}).id, rs.map(function (r) { return [r.id, r.id + " " + r.title]; })) : "") +
        switchCtl("收合已完成的步驟", "togFcol", P.fcollapse, "只留一行摘要，點「展開」再看");
    },
    center: function () {
      var r = curReq();
      if (!r) return '<div class="sec"><div class="empty">還沒有需求。按右上「新增需求」，或在左側聊天室說「新增需求：標題」。</div></div>';
      return FM.steps.map(function (m) { return fbox(r, m); }).join("");
    },
    right: function () {
      var r = curReq(); if (!r) return '<div class="small mute">沒有需求</div>';
      var n = S.fsel || r.current, m = FM.steps[n - 1], s = stepOf(r, n), ck = CFS[s.status], cat = {};
      FM.skill_catalog.forEach(function (c) { cat[c.name] = c; });
      return '<div class="rt-h">Step ' + n + " · " + esc(m.title) + '</div><div class="row">' + chip(ck[0], ck[1]) + chip(r.id, "gray") + "</div>" +
        '<div class="rt-sec"><h2>這一步做什麼</h2><div class="sm13">' + esc(m.how) + "</div></div>" +
        '<div class="rt-sec"><h2>使用的技能</h2>' + (s.skills.map(function (x) { var c = cat[x]; return '<div class="inner sm13"><b class="mono">' + esc(x) + "</b>" + (c ? "<br>" + esc(c.desc) : "") + "</div>"; }).join("") || '<div class="hint">還沒選技能。在方塊上按「技能設定」。</div>') + "</div>" +
        '<div class="rt-sec"><h2>產出</h2>' + (s.path ? '<div class="mono small" style="word-break:break-all">' + esc(s.path) + '</div><div class="small mute">v' + s.version + " · " + esc(s.hash || "") + " · " + esc((s.updated_at || "").slice(0, 16)) + "</div>" : '<div class="hint">尚未產生</div>') + '<div class="small mute">寫入資料表：' + esc(TABLES[n]) + "</div></div>" +
        '<div class="rt-sec"><h2>在聊天室這樣說</h2>' + CHAT[n].map(function (c) { return '<div class="inner sm13">' + esc(c) + "</div>"; }).join("") + "</div>";
    }
  };

  // ---------- 頁面：⑥系統架構 ----------
  var AW = 148, AH = 64;
  function archCanvas(d) {
    var pos = {}, W = 0, H = 0, svgs = "", lbls = "", cls0 = "";
    d.nodes.forEach(function (n) { pos[n.id] = { x: 24 + 200 * n.col, y: n.y - 32, cy: n.y }; W = Math.max(W, pos[n.id].x + AW + 24); H = Math.max(H, n.y + 32 + 48); });
    var nm = {}; d.nodes.forEach(function (n) { nm[n.id] = n.id + " " + n.name; });
    var elbow = {}; d.edges.forEach(function (e) { var a = pos[e.src], b = pos[e.dst]; if (a && b && a.x !== b.x && a.y !== b.y) (elbow[e.src] = elbow[e.src] || []).push(e); });
    var cnt = {};
    d.edges.forEach(function (e) {
      var a = pos[e.src], b = pos[e.dst]; if (!a || !b) return;
      var cls = e.style === "dashed" ? "dash" : "", lab = "從 " + nm[e.src] + " 到 " + nm[e.dst] + (e.label ? "（" + e.label + "）" : "");
      if (a.x === b.x) {                                                     // 同欄：垂直
        var down = a.y < b.y, pair = d.edges.some(function (o) { return o.src === e.dst && o.dst === e.src; }), xl = a.x + Math.round(AW * (pair ? (down ? 1 / 3 : 2 / 3) : 1 / 2));
        var y1 = down ? a.y + AH : a.y, y2 = down ? b.y - 1 : b.y + AH + 1;
        svgs += segSvg("v", xl, y1, xl, y2, true, cls, lab);
        if (e.label) lbls += '<span class="albl" style="top:' + Math.round((y1 + y2) / 2 - 8) + "px;left:" + (pair && down ? xl - 8 : xl + 8) + "px" + (pair && down ? ";transform:translateX(-100%)" : "") + '">' + esc(e.label) + "</span>";
      } else if (a.y === b.y && b.x > a.x) {                                 // 同列：水平直線
        var xs = a.x + AW, xt = b.x - 1; svgs += segSvg("h", xs, a.cy, xt, a.cy, true, cls, lab);
        if (e.label) lbls += '<span class="albl" style="top:' + (a.cy - 24) + "px;left:" + Math.round((xs + xt) / 2) + 'px;transform:translateX(-50%)">' + esc(e.label) + "</span>";
      } else {                                                               // 其他：水平 → 垂直 → 水平
        var L = (elbow[e.src] || []).slice().sort(function (p, q) { return pos[p.dst].cy - pos[q.dst].cy; }), idx = L.indexOf(e), k = L.length;
        var ys = a.y + Math.round(AH * (idx + 1) / (k + 1)), xs2 = a.x + AW, xt2 = b.x - 1, yt = b.cy; cnt[e.src] = (cnt[e.src] || 0); var xv = xs2 + 26 + 14 * cnt[e.src]++;
        svgs += segSvg("h", xs2, ys, xv, ys, false, cls) + segSvg("v", xv, ys, xv, yt, false, cls) + segSvg("h", xv, yt, xt2, yt, true, cls, lab);
        if (e.label) lbls += '<span class="albl" style="top:' + (yt - 24) + "px;left:" + (xv + 6) + 'px">' + esc(e.label) + "</span>";
      }
    });
    var nodes = d.nodes.map(function (n) { var p = pos[n.id]; return '<button class="anode k-' + n.kind + '" style="left:' + p.x + "px;top:" + p.y + 'px" aria-pressed="' + (S.archNode === n.id) + '" ' + A("archnode", n.id) + "><b>" + esc(n.id + " " + n.name) + "</b><span>" + esc(n.descr || "") + "</span></button>"; }).join("");
    var cols = ["自建：訂單服務", "公司 infra", "自建：通知服務", "公司 infra", "外部"], ct = "";
    for (var c = 0; c <= Math.max.apply(null, d.nodes.map(function (n) { return n.col; })); c++) ct += '<span class="collab" style="left:' + (24 + 200 * c) + 'px">' + (cols[c] || "") + "</span>";
    return '<div class="scrollx dagwrap"><div class="archbox" style="width:' + Math.max(W, 996) + "px;height:" + Math.max(H, 300) + 'px">' + svgs + lbls + nodes + ct + "</div></div>";
  }
  function pendInfra() { return D.arch.infra_updates.filter(function (u) { return u.status === "pending"; }); }
  var VERD = { ok: ["符合", "green"], ok_optimize: ["符合，可再優化", "amber"], adjust: ["需要調整", "amber"], gap: ["缺口", "pink"] };
  function impact() {
    var pend = pendInfra(), ids = pend.map(function (u) { return u.component_id; }), d = D.arch.diagrams[0]; if (!d || !ids.length) return "";
    var nodes = d.nodes.filter(function (n) { return ids.indexOf(n.infra_id) >= 0; }).map(function (n) { return n.id + " " + n.name; });
    var ass = d.assessments.filter(function (a) { return a.infra_ids.some(function (i) { return ids.indexOf(i) >= 0; }); }).map(function (a) { return a.feature_id; });
    return "套用後會影響：架構圖的 " + (nodes.join("、") || "—") + "，以及 " + (ass.join("、") || "—") + " 的評估結果。";
  }
  var ARCH = {
    head: function () { return { title: "系統架構", sub: "上傳技能就能畫圖；掛上評估技能和公司 infra reference，需求會被對應到架構，缺口也會標出來。", act: '<a class="btn" href="#dag">回到需求 DAG</a>' }; },
    left: function () {
      var R = D.arch, sk = R.assets.filter(function (a) { return a.kind === "skill"; }), rf = R.assets.filter(function (a) { return a.kind === "reference"; }), np = pendInfra().length;
      function asset(a) { return '<div class="skillcard"><div class="row"><span class="n">' + esc(a.name) + "</span>" + (a.name.indexOf("infra") >= 0 && np ? chip(np + " 項有更新", "amber") : chip(a.mounted ? "已掛載" : "未掛載", a.mounted ? "green" : "gray")) + '</div><div class="d">' + esc(a.note || "") + '</div><button class="btn sm" ' + A("addop", [{ op: "asset.set", id: a.id, mounted: a.mounted ? 0 : 1, expect: { mounted: a.mounted } }, (a.mounted ? "卸載 " : "掛載 ") + a.name]) + ">" + (a.mounted ? "卸載" : "掛載") + "</button></div>"; }
      return setH("畫圖技能") + sk.map(asset).join("") + '<div class="dashbox">上傳自己的技能（.skill 或 SKILL.md），之後就能用它畫圖。<br><input type="file" aria-label="上傳畫圖技能" ' + A("upload", "skill") + "></div>" +
        '<div class="settings" style="margin-top:4px">' + setH("評估技能與參考") + rf.map(asset).join("") + '<div class="dashbox">上傳參考文件（PDF、MD、drawio），評估時會一起讀。<br><input type="file" aria-label="上傳參考文件" ' + A("upload", "reference") + "></div></div>";
    },
    center: function () {
      var R = D.arch, d = R.diagrams[0], h = "";
      if (d) {
        h += '<section class="sec" aria-label="架構圖"><div class="sh"><h2>' + esc(d.title) + "</h2>" + chip("由 " + (d.skill || "diagram-design") + " 繪製", "blue") + "</div>" +
          '<div class="tools"><button class="btn sm on" aria-pressed="true">選取</button><button class="btn sm" ' + A("addnode", d.id) + ">方塊</button><button class=\"btn sm\" " + A("addedge", d.id) + ">箭頭</button><button class=\"btn sm\" " + A("textnode", d.id) + ">文字</button>" +
          '<label class="sr-only" for="redraw">用技能重繪</label><select id="redraw"><option>用技能重繪</option><option>diagram-design</option><option>tmic-handover-flow-drawing</option></select><button class="btn sm" ' + A("redraw", d.id) + '>重繪</button><span class="sp"></span><button class="btn sm" ' + A("needclaude", "匯出 PNG") + '>匯出 PNG</button><button class="btn pri" ' + A("needclaude", "存成設計文件") + ">存成設計文件</button></div>" +
          '<div class="legend"><span><i class="k-self" style="border:1px solid"></i>自建</span><span><i class="k-infra" style="border:1px solid"></i>公司 infra</span><span><i class="k-external" style="border:1px solid"></i>外部</span><span>虛線＝失敗重送</span></div>' + archCanvas(d) +
          '<p class="hint">每個方塊和箭頭都可以點選、改字（放進指令籃）。圖會跟著右邊的需求評估一起存進專案資料夾。</p></section>';
      } else h += '<section class="sec"><div class="empty">還沒有架構圖。</div></section>';
      var pend = pendInfra(), imp = impact(), L = R.last_sync;
      h += '<section class="sec" aria-label="公司 infra reference"><div class="sh"><h2>公司 infra reference</h2>' + chip(L ? "最後同步 " + md(L.at) + " " + L.at.slice(11, 16) : "尚未同步") + '</div><div class="hint">評估時讀的是這份清單。公司 infra 改了，就在這裡同步，再重新評估受影響的需求。</div><div class="scrollx"><table style="min-width:720px"><tr><th>元件</th><th>提供者</th><th>版本</th><th>更新日</th><th>這次變動</th><th>狀態</th></tr>' +
        R.infra.map(function (i) {
          var u = pend.filter(function (x) { return x.component_id === i.id; })[0];
          return "<tr><td><b>" + esc(i.name) + "</b></td><td>" + esc(i.provider || "—") + "</td><td>" + esc(u ? u.new_version : i.version) + "</td><td>" + md(u ? u.new_updated_on : i.updated_on) + "</td><td>" + esc(u ? u.change_note : "—") + "</td><td>" + (u ? chip("有更新", "amber") + ' <button class="btn sm" ' + A("diff", u.component_id) + ">查看差異</button>" : chip("已同步", "green")) + "</td></tr>";
        }).join("") + "</table></div>" + (imp ? '<div class="warnbar">' + esc(imp) + "</div>" : "") +
        '<div class="row"><button class="btn" ' + A("infrasync") + '>從 infra 目錄同步</button><button class="btn pri" ' + A("addop", [{ op: "infra.apply" }, "套用全部 infra 更新"]) + (pend.length ? "" : " disabled") + '>套用更新到 reference</button><a href="#handoff" ' + A("gohand", "dreaming") + ">交接 infra reference</a></div></section>";
      return h;
    },
    right: function () {
      var R = D.arch, d = R.diagrams[0], h = "";
      if (S.diff) {
        var u = pendInfra().filter(function (x) { return x.component_id === S.diff; })[0], c = byId(R.infra, S.diff);
        if (u && c) h += '<div class="rev"><div class="rt-h">' + esc(c.name) + " 差異</div><div class=\"sm13\">" + esc(c.version) + " → " + esc(u.new_version) + "</div><div class=\"sm13\"><b>這次變動</b><br>" + esc(u.change_note || "—") + "</div><div class=\"sm13\"><b>會影響的方塊與需求</b><br>" + esc(impact()) + '</div><button class="btn sm" ' + A("diff", null) + ">關閉差異</button></div>";
      }
      h += '<div class="rt-h">需求對應評估</div><div class="row">' + chip("plan-system-design", "amber") + '</div><div class="hint">逐一檢查 DAG 的需求，在架構圖上有沒有對應的元件、公司 infra 能不能支撐。</div>';
      if (S.archNode && d) { var n = byId(d.nodes, S.archNode); if (n) h += '<div class="inner sm13"><b>' + esc(n.id + " " + n.name) + "</b> " + chip({ self: "自建", infra: "公司 infra", external: "外部" }[n.kind], { self: "blue", infra: "amber", external: "gray" }[n.kind]) + '<br>' + esc(n.descr || "") + '<div class="row" style="margin-top:6px"><button class="btn sm" ' + A("textnode", [d.id, n.id]) + ">改文字</button><button class=\"btn sm\" " + A("addop", [{ op: "arch.node.remove", diagram: d.id, id: n.id }, "刪除方塊 " + n.name]) + ">刪除方塊</button><button class=\"btn sm\" " + A("archnode", n.id) + ">取消選取</button></div></div>"; }
      var ass = d ? d.assessments : [];
      h += ass.map(function (a) {
        var v = VERD[a.verdict] || [a.verdict, "gray"], hit = S.archNode && a.node_ids.indexOf(S.archNode) >= 0;
        return '<div class="rev"' + (hit ? ' style="border-color:var(--accent)"' : "") + '><div class="row"><b class="sm13">' + esc(a.feature_id + " " + (a.ftitle || "")) + "</b>" + chip(v[0], v[1]) + (a.stale ? chip("已過期", "terra") : "") + '</div><div class="small mute">對應 ' + esc(a.node_ids.map(function (i) { var n = d && byId(d.nodes, i); return i + (n ? " " + n.name : ""); }).join("、") || "—") + '</div><div class="sm13">' + esc(a.rationale) + "</div></div>";
      }).join("") || '<div class="hint">尚無評估</div>';
      return h + '<div class="row"><button class="btn" ' + A("addop", [{ op: "arch.reassess" }, "重新評估過期的需求"]) + '>重新評估</button><button class="btn pri" ' + A("needclaude", "產生評估報告") + '>產生評估報告</button></div><div class="row"><button class="btn sm" ' + A("redraw", d ? d.id : "") + ">依結果更新架構圖</button></div>";
    }
  };

  // ---------- 頁面：⑦Dreaming ----------
  var DREAM = {
    head: function () { return { title: "Dreaming", sub: "定期把專案與資料夾裡的對話整理成筆記，再整理成 LLM wiki，經過 review，最後得到一份濃縮的 domain knowledge。", act: '<a href="#handoff" ' + A("gohand", "dreaming") + ">交接 Dreaming</a><button class=\"btn pri\" " + A("runall") + ">立即執行全部</button>" }; },
    left: function () {
      var R = D.dream;
      return R.jobs.map(function (j) { return switchCtl(j.id === "D1" ? "Dreaming 1：抽取筆記" : j.id === "D2" ? "Dreaming 2：整理 LLM wiki" : j.name, "togJob", j.enabled, "下次 " + j.next.replace("（台北時間）", ""), j.id); }).join("") +
        '<div class="fld" role="group" aria-label="讀取範圍">讀取範圍' + chkCtl("Project「" + D.project + "」的對話", "togScope", P.dreamScope.project, "project") + chkCtl("working folder 的對話", "togScope", P.dreamScope.folder, "folder") + chkCtl("dreaming/inbox/", "togScope", P.dreamScope.inbox, "inbox") + "</div>" + '<div class="hint">這裡只是快速開關；完整設定在中欄的排程卡片。</div>';
    },
    center: function () {
      var R = D.dream, d1 = byId(R.jobs, "D1"), pend = R.pending_reviews, dom = R.domain;
      var h = '<section class="sec" aria-label="流程"><div class="sh"><h2>流程</h2>' + (D.sample ? chip("範例資料") : "") + '</div><div class="flow"><div class="step"><b><span class="num">1</span>來源對話</b>Project 與 working folder 的對話' + (d1 && d1.last ? chip("上次讀 " + (d1.last.stats.read || 0) + " 段", "blue") : "") + '</div><span class="arrow">›</span><div class="step"><b><span class="num">2</span>Dreaming 1：抽取筆記</b>' + esc(d1 ? d1.cron : "") + "，把對話裡的決策、概念、經驗抽成筆記<span class=\"mono\">dreaming/notes/</span></div><span class=\"arrow\">›</span><div class=\"step\"><b><span class=\"num\">3</span>Dreaming 2：整理 LLM wiki</b>" + esc((byId(R.jobs, "D2") || {}).cron || "") + "，把筆記合併成 wiki 頁<span class=\"mono\">dreaming/wiki/</span></div><span class=\"arrow\">›</span><div class=\"step\"><b><span class=\"num\">4</span>Review</b>你核准後才併入，不會自己改掉舊內容" + chip("待審 " + pend + " 項", "amber") + '</div><span class="arrow">›</span><div class="step"><b><span class="num">5</span>Domain knowledge</b>濃縮過的領域知識，可給其他 session 使用<span class="mono">' + esc(dom ? dom.path : "domain/") + "</span></div></div></section>";
      h += '<div class="grid">' + R.jobs.map(function (j) {
        var sc = j.scope || {}, lr = j.last, st = lr ? lr.stats || {} : {}, stx = Object.keys(st).map(function (k) { return ({ read: "讀", notes: "產出筆記", updated: "更新頁", review: "待 review" }[k] || k) + " " + st[k]; }).join("，");
        return '<section class="sec" aria-label="' + esc(j.name) + '"><div class="sh"><h2>' + esc(j.id === "D1" ? "Dreaming 1：抽取筆記" : j.id === "D2" ? "Dreaming 2：整理 LLM wiki" : j.name) + "</h2>" + chip(j.cron, "blue") + chip(j.enabled ? "已啟用" : "已停用", j.enabled ? "green" : "gray") + '</div><div class="kv" style="grid-template-columns:76px 1fr"><div>下次執行</div><div>' + esc(j.next) + "</div><div>上次執行</div><div>" + (lr ? md(lr.started_at) + " " + lr.started_at.slice(11, 16) + " · " + (lr.status === "success" ? "成功" : "失敗") + (stx ? " · " + esc(stx) : "") : "尚無") + "</div><div>讀取範圍</div><div>" + esc((sc.read || []).join("；") || "—") + "</div><div>輸出</div><div class=\"mono\">" + esc(j.out_dir || "—") + "</div>" + (sc.extract ? "<div>抽取內容</div><div>" + esc(Array.isArray(sc.extract) ? sc.extract.join("、") : sc.extract) + "</div>" : "") + '</div><div class="row"><button class="btn sm" ' + A("addop", [{ op: "dream.run", job: j.id }, "請 Claude 跑 " + j.id]) + ">立即執行</button><button class=\"btn sm\" " + A("jobedit", j.id) + ">編輯排程</button><a href=\"#handoff\" " + A("gohand", "schedule") + ">交接這個排程</a></div></section>";
      }).join("") + "</div>";
      h += '<section class="sec" aria-label="筆記收件匣"><div class="sh"><h2>筆記收件匣</h2></div><div class="scrollx"><table style="min-width:640px"><tr><th>日期</th><th>筆記</th><th>來源</th><th>抽出</th><th>狀態</th></tr>' + R.notes.map(function (n) {
        var cn = { decision: "決策", concept: "概念", experience: "經驗", fact: "事實" };
        return "<tr><td>" + md(n.day) + "</td><td><b>" + esc(n.title) + '</b><div class="mono small mute">' + esc(n.path.replace(/^dreaming\//, "")) + "</div></td><td>" + esc(n.source_ref || n.source_kind) + "</td><td>" + esc(Object.keys(n.counts || {}).map(function (k) { return (cn[k] || k) + " " + n.counts[k]; }).join(" · ")) + "</td><td>" + chip(n.status === "merged" ? "已併入 wiki" : n.status === "dropped" ? "已丟棄" : "待併入", n.status === "merged" ? "green" : "amber") + "</td></tr>";
      }).join("") + '</table></div><div class="hint">筆記是 Markdown 檔，直接放在 working folder，你也可以自己打開或修改。</div></section>';
      h += '<section class="sec" aria-label="domain knowledge"><div class="sh"><h2>濃縮的 domain knowledge</h2>' + (dom ? chip(dom.name, "blue") + chip("v" + dom.version + " · " + (dom.status === "approved" ? "已核准" : "草稿") + " " + R.wiki_pages.length + " 頁", dom.status === "approved" ? "green" : "amber") : "") + '</div><div class="grid">' + '<div>' + (R.domain_bullets.length ? '<ul class="stepl">' + R.domain_bullets.map(function (b) { return "<li>" + esc(b) + "</li>"; }).join("") + "</ul>" : '<div class="hint">尚無</div>') + "</div>" +
        (dom ? '<div class="inner sm13" style="align-self:flex-start"><div>涵蓋來源 ' + ((dom.covers || {}).notes || "—") + " 則筆記 · " + ((dom.covers || {}).pages || R.wiki_pages.length) + " 頁 wiki</div><div>上次核准 " + md(dom.approved_at) + '</div><div>輸出位置 <span class="mono">' + esc(dom.path) + "</span></div>" +
          '<div class="row" style="margin-top:8px"><button class="btn pri" ' + A("needclaude", "輸出 domain-knowledge.md") + ">輸出 domain-knowledge.md</button>" + (dom.status === "draft" ? '<button class="btn" ' + A("addop", [{ op: "domain.approve", id: dom.id }, "核准 domain v" + dom.version]) + ">核准</button>" : "") + '<a href="#handoff" ' + A("gohand", "dreaming") + ">交接這份知識</a></div></div>" : "") + "</div></section>";
      return h;
    },
    right: function () {
      var R = D.dream, pend = R.reviews.filter(function (r) { return r.status === "pending"; });
      var h = '<div class="rt-h">Review</div><div class="row">' + chip("待審 " + pend.length + " 項", "amber") + '<button class="btn sm" ' + A("addop", [{ op: "dream.sync" }, "掃描 dreaming/ 資料夾同步"]) + ">同步資料夾</button></div>";
      return h + (pend.map(function (r) {
        var conf = { high: ["高", "green"], mid: ["中", "amber"], low: ["低", "pink"] }[r.confidence];
        return '<div class="rev"><div class="row">' + chip(r.kind === "new" ? "新增頁" : "更新頁", r.kind === "new" ? "blue" : "amber") + chip("信心 " + conf[0], conf[1]) + '</div><div class="mono small" style="word-break:break-all">' + esc(r.page_path) + '</div><div class="small mute">來源 ' + r.source_notes.length + " 則筆記" + (r.conflict ? " · 與舊內容有衝突" : "") + '</div><div class="sm13">' + esc(r.summary || "") + "</div>" +
          (r.diff ? '<div class="col">' + String(r.diff).split("\n").map(function (l) { return '<div class="' + (l.charAt(0) === "−" || l.charAt(0) === "-" ? "diffm" : "diffp") + '">' + esc(l) + "</div>"; }).join("") + "</div>" : "") +
          (r.conflict ? '<label class="fld">處理方式<select ' + A("setRes", r.id) + '><option value="">請選擇…</option>' + [["keep_new", "保留新的"], ["keep_old", "保留舊的"], ["merged_manually", "我已手動合併"]].map(function (o) { return '<option value="' + o[0] + '"' + (S.resolution[r.id] === o[0] ? " selected" : "") + ">" + o[1] + "</option>"; }).join("") + "</select></label>" : "") +
          '<div class="row"><button class="btn pri" ' + A("approve", [r.id, r.conflict, r.page_path]) + ">核准</button><button class=\"btn\" " + A("reject", [r.id, r.page_path]) + ">退回</button><button class=\"btn\" " + A("needclaude", "直接改 " + r.proposed_path + " 再核准") + ">編輯</button></div></div>";
      }).join("") || '<div class="hint">沒有待審項目</div>');
    }
  };

  // ---------- 頁面：⑧交接 ----------
  function stagedIds(scn, sc) { var all = load("handoff:stage", {}); return all[scn] || sc.items.map(function (i) { return i.id; }); }
  function setStaged(scn, ids) { var all = load("handoff:stage", {}); all[scn] = ids; save("handoff:stage", all); }
  var HAND = {
    head: function () { return { title: "交接 Handoff", sub: "把任務卡片、排程或 Dreaming 交給同事或 Claude agent。系統先自動整理一份交接包，你確認後送出，對方確認接手才算完成。", act: "" }; },
    left: function () { return setH("入口切換") + ["task", "schedule", "dreaming"].filter(function (k) { return D.handoff.scenarios[k]; }).map(function (k) { return '<button class="btn' + (P.hScn === k ? " on" : "") + '" style="justify-content:flex-start;width:100%" aria-pressed="' + (P.hScn === k) + '" ' + A("setScn", k) + ">" + esc(D.handoff.scenarios[k].label) + "</button>"; }).join(""); },
    center: function () {
      var H = D.handoff, scn = H.scenarios[P.hScn] ? P.hScn : "task", sc = H.scenarios[scn]; if (!sc) return '<section class="sec"><div class="empty">沒有可交接的項目。</div></section>';
      var ids = stagedIds(scn, sc), rs = H.remote_status || {}, rc = rs.code || {}, pending = D.tasks.filter(function (t) { return t.handoff_state === "pending"; });
      var h = '<section class="sec" aria-label="交接包"><div class="sh"><h2>' + esc(sc.title) + "</h2>" + (D.sample ? chip("範例資料") : "") + '</div><div class="small mute">' + esc(sc.sub) + '</div><div class="rt-h">交接包內容（點一下可以加入或移除）</div><div class="col">' +
        sc.items.map(function (i) { var on = ids.indexOf(i.id) >= 0; return '<button class="item' + (on ? "" : " off") + '" aria-pressed="' + on + '" ' + A("hitem", [scn, i.id]) + '><span class="bx" aria-hidden="true">' + (on ? "✓" : "") + '</span><span class="tx"><b>' + esc(i.title) + "</b><span>" + esc(i.desc) + "</span></span>" + chip(i.chip) + "</button>"; }).join("") +
        '</div><div class="rt-h">自動產生的交接說明（預覽）</div><div class="preview">' + esc(sc.preview.join("\n")) + "</div></section>";
      h += '<section class="sec" aria-label="狀態"><div class="sh"><h2>提交狀態</h2>' + chip("ahead " + (rc.ahead || 0) + " · behind " + (rc.behind || 0) + (rc.acked ? " · 上次 ack " + rc.acked : " · 尚無 ack")) + "</div>" +
        (H.outbox_unacked.length ? H.outbox_unacked.map(function (o) { return '<div class="inner"><div class="row"><b class="mono small">' + esc(o.file) + '</b><span class="sp"></span><button class="btn sm" ' + A("copypk", o.file) + ">複製封包</button></div></div>"; }).join("") : '<div class="hint">還沒有待貼給對方的封包。按右邊「送出交接」會放進 handoff.commit，由 Claude 產生封包後會出現在這裡。</div>') +
        (pending.length ? '<div class="rt-h">等待確認的交接</div>' + pending.map(function (t) { return '<div class="li"><div style="flex:1"><b class="mono sm13">' + t.id + "</b> " + esc(t.title) + '<div class="small mute">→ ' + esc(t.handoff_to) + '</div></div><button class="btn sm" ' + A("addop", [{ op: "handoff.confirm", id: t.id }, t.id + " 確認交接"]) + ">已確認</button></div>"; }).join("") : "") +
        (H.log.length ? '<div class="rt-h">封包紀錄</div><div class="scrollx"><table><tr><th>id</th><th>方向</th><th>對象</th><th>commit</th></tr>' + H.log.slice(-8).reverse().map(function (e) { return '<tr><td class="mono">' + esc(e.id) + "</td><td>" + chip(e.dir === "out" ? "送出" : "收到", e.dir === "out" ? "blue" : "green") + "</td><td>" + esc(e.to || e.from) + '</td><td class="mono">' + esc((e.commit || "").slice(0, 8)) + "</td></tr>"; }).join("") + "</table></div>" : "") + "</section>";
      h += '<section class="sec" aria-label="三個入口"><div class="sh"><h2>三個入口</h2></div><div class="grid"><div class="inner sm13"><b>看板上的任務卡片</b><br>右欄詳情裡有「交接」，已交接的卡片會顯示「待確認」。<br><a href="#main">前往看板</a></div><div class="inner sm13"><b>時程頁的每一列</b><br>最右邊的「交接」會連同前置任務和排程一起打包。<br><a href="#timeline">前往時程</a></div><div class="inner sm13"><b>Dreaming 的排程與知識庫</b><br>排程卡片和 domain knowledge 都有「交接」，排程與審核權責一起轉移。<br><a href="#dreaming">前往 Dreaming</a></div></div></section>';
      return h;
    },
    right: function () {
      var H = D.handoff, scn = H.scenarios[P.hScn] ? P.hScn : "task", sc = H.scenarios[scn]; if (!sc) return "";
      var ids = stagedIds(scn, sc), rs = H.remote_status || {}, ahead = (rs[S.h.to] || {}).ahead || 0;
      var op = { op: "handoff.commit", to: S.h.to, scenario: scn, task_id: sc.task_id, feature: sc.feature, items: ids, message: S.h.note || sc.title };
      if (ahead && S.h.stack) op.stack = true;
      function sel(label, key, opts) { return '<label class="fld">' + label + '<select data-bind="h.' + key + '">' + opts.map(function (o) { var v = o[0] || o, l = o[1] || o; return '<option value="' + esc(v) + '"' + (S.h[key] === v ? " selected" : "") + ">" + esc(l) + "</option>"; }).join("") + "</select></label>"; }
      var h = '<div class="rt-h">交接給誰</div>' + sel("接收方", "to", H.receivers.map(function (r) { return [r.id, r.label]; })) + sel("生效時間", "when", ["確認後立即生效", "明天 09:00", "指定日期"]) + sel("交接後我的角色", "role", ["保留唯讀", "繼續協作", "完全移出"]) +
        '<label class="fld">給對方的備註<textarea data-bind="h.note" placeholder="例如：先看決策，再看風險">' + esc(S.h.note) + "</textarea></label>" +
        (ahead ? '<label class="chk"><input type="checkbox" data-bind="h.stack" ' + (S.h.stack ? "checked" : "") + '> 前一個還沒被確認，仍要連續送出（stack）</label>' : "") +
        '<div class="row"><button class="btn' + (S.h.preview ? " on" : "") + '" aria-pressed="' + S.h.preview + '" ' + A("hprev") + '>預覽交接單</button><button class="btn pri" ' + A("hsend", op) + ">送出交接</button></div>" + (S.h.preview ? opBox(op) : "");
      if (S.sent) h += '<div class="okbar" role="status">已送出，等待對方確認</div><ol class="stepl"><li>已送出交接單（已放進指令籃）</li><li>對方確認接手</li><li>責任與排程轉移完成</li></ol>';
      return h + '<div class="hint">對方確認之前，負責人還是你；確認後，通知、排程失敗訊息和審核都改送給新的負責人。</div>';
    }
  };

  // ---------- 頁面：⑨報告 ----------
  var REPORT = {
    head: function () { return { title: "專案報告", sub: "截至 " + D.report.as_of + "，由資料庫的任務資料自動產生。", act: '<button class="btn" ' + A("addop", [{ op: "report.refresh" }, "重新產生報告（dist/report.md）"]) + ">輸出 Markdown</button><button class=\"btn\" " + A("addop", [{ op: "view.refresh" }, "重建畫面"]) + ">重建畫面</button>" }; },
    left: function () { return segCtl("完成率算法", "setAlgo", P.algo, [["average", "簡單平均"], ["weighted", "依工作天加權"]]) + '<div class="hint">兩種結果都已算好放在資料裡，切換只改顯示，不改設定。</div>' + switchCtl("顯示其他提醒", "togRem", P.showRem); },
    center: function () {
      var R = D.report, k = R.kpi, w = P.algo === "weighted", comp = w ? k.completion_weighted : k.completion_average;
      var h = '<div class="row" style="align-items:stretch">' + [[comp + "%", "整體完成率（" + k.total + " 個任務的" + (w ? "工作天加權" : "平均") + "）"], [k.done + " / " + k.total, "已完成任務（" + k.review + " 個在 Review）"], [k.expected_finish ? md(k.expected_finish) : "—", "預計完工（" + (k.on_track ? "目前照計畫" : "有延誤") + "）"], [k.risks + " 項", "風險（見右欄風險與卡點）"]].map(function (x) { return '<div class="kpi"><div class="v">' + esc(x[0]) + '</div><div class="l">' + esc(x[1]) + "</div></div>"; }).join("") + "</div>";
      h += '<section class="sec" aria-label="各階段完成比例"><div class="sh"><h2>各階段完成比例</h2></div>' + R.stages.map(function (s) { var p = w ? s.pct_weighted : s.pct_average; return '<div class="srow"><span class="nm">' + esc(s.stage) + '</span><div class="bar big' + (p === 100 ? " ok" : "") + '"><i style="width:' + p + '%"></i></div><span class="pc">' + p + '%</span></div>'; }).join("") + '<div class="hint">完成率是 ' + k.total + " 個任務各自完成%的" + (w ? "工作天加權平均" : "簡單平均") + "；階段比例是該階段任務用同一算法算出的結果。</div></section>";
      h += '<section class="sec" aria-label="系統設計建議摘要"><div class="sh"><h2>系統設計建議摘要</h2></div>' + (R.advice.map(function (a) { return '<div class="sm13"><b>' + esc(a.body.split("：")[0]) + "：</b>" + esc(a.body.split("：").slice(1).join("：")) + (a.task_id ? " (" + esc(a.task_id) + ")" : "") + (a.approved ? " " + chip("已採用", "green") : "") + "</div>"; }).join("") || '<div class="hint">沒有建議</div>') + "</section>";
      h += '<section class="sec" aria-label="最近的變更紀錄"><div class="sh"><h2>最近的變更紀錄</h2></div>' + (D.events.length ? '<div class="scrollx"><table>' + D.events.map(function (e) { return '<tr><td class="small">' + esc(e.at) + "</td><td class=\"mono\">" + esc(e.entity) + "</td><td class=\"small\">" + esc(e.note || e.kind) + "</td><td class=\"small\">" + esc(e.who) + "</td></tr>"; }).join("") + "</table></div>" : '<div class="hint">還沒有變更</div>') + "</section>";
      return h;
    },
    right: function () {
      var R = D.report, h = '<div class="rt-h">風險與卡點</div>' + (R.risks.map(function (r) { return '<div class="riskc"><b>' + esc(r.title) + "</b>" + esc(r.detail) + "</div>"; }).join("") || '<div class="hint">沒有</div>');
      if (P.showRem) h += '<div class="rt-h">其他提醒（不計入風險數）</div>' + (R.reminders.map(function (r) { return '<div class="inner sm13">' + esc(r.text) + "</div>"; }).join("") || '<div class="hint">沒有</div>');
      return h + '<div class="rt-h">下一步</div><ol class="stepl">' + R.next.map(function (n) { return "<li>" + esc(n) + "</li>"; }).join("") + "</ol>";
    }
  };

  var PG = { main: BOARD, timeline: TIMELINE, dag: DAG, sdd: SDD, req: REQ, arch: ARCH, dreaming: DREAM, handoff: HAND, report: REPORT };
  var NAVBADGE = function () { return { req: approvals(), main: D.tasks.filter(function (t) { return t.approval === "pending"; }).length, arch: pendInfra().length, dreaming: D.dream.pending_reviews, report: D.report.kpi.risks }; };

  // ---------- 外殼 ----------
  function focusOn() { return P.left === "rail" && P.right === "closed"; }
  function headerHtml() {
    var n = B.count(), full = P.left === "full", open = P.right === "open";
    return '<button class="btn hd" aria-expanded="' + full + '" aria-controls="left" ' + A("togLeft") + ">" + icon(full ? ARROW_L : ARROW_R, 2, "ico18") + (full ? "收合選項" : "展開選項") + "</button>" +
      '<span class="name">' + esc(FM.header_prefix || "Coding Factory") + ": Project " + esc(D.project) + ", " + esc(FM.phase || "spec") + "</span>" + (D.sample ? chip("範例資料") : "") + '<span class="sp"></span><span class="meta">本機 SQLite · ' + esc(D.db_name) + '</span><span class="meta">rev ' + D.rev + " · " + esc(D.generated_at.slice(5, 16).replace("-", "/")) + " · 唯讀快照</span>" +
      (PERSIST ? "" : '<span class="nosave" role="status">本次不保存</span>') +
      '<button class="btn hd" aria-expanded="' + S.drawer + '" aria-controls="drawer" ' + A("drawer") + ">指令籃" + (n ? ' <span class="badge" aria-label="' + n + ' 個操作">' + n + "</span>" : "") + "</button>" +
      '<button class="btn hd' + (focusOn() ? " on" : "") + '" aria-pressed="' + focusOn() + '" ' + A("focus") + ">專注模式</button>" +
      '<button class="btn hd" aria-expanded="' + open + '" aria-controls="right" ' + A("togRight") + ">" + (open ? "收起詳情" : "展開詳情") + icon(open ? ARROW_R : ARROW_L, 2, "ico18") + "</button>";
  }
  function navHtml(r) {
    var bd = NAVBADGE();
    return '<nav class="nav" aria-label="頁面"><div class="nav-h">頁面</div>' + PAGES.map(function (p) {
      return '<a href="#' + p[0] + '"' + (p[0] === r ? ' aria-current="page"' : "") + (P.left === "rail" ? ' title="' + p[1] + '" aria-label="' + p[1] + '"' : "") + ">" + icon(p[2]) + '<span class="navtxt">' + p[1] + "</span>" + (bd[p[0]] && P.left === "full" ? ' <span class="chip chip-terra" style="margin-left:auto">' + bd[p[0]] + "</span>" : "") + "</a>";
    }).join("") + "</nav>";
  }
  var lastRev = null;
  function draw() {
    var r = route(), pg = PG[r], sc = [$left.scrollTop, $center.scrollTop, $right.scrollTop], act = document.activeElement, fid = act && act.getAttribute && act.getAttribute("data-act") ? act.getAttribute("data-act") + "|" + (act.getAttribute("data-p") || "") : null, was = act && act.id;
    var hd = pg.head();
    $top.innerHTML = headerHtml();
    $left.className = "left" + (P.left === "rail" ? " rail" : "");
    var lf = pg.left();
    $left.innerHTML = navHtml(r) + (P.left === "full" && lf ? '<div class="settings"><div class="set-h" style="margin:0">檢視設定</div>' + lf + "</div>" : "");
    $center.innerHTML = stepperHtml() + '<div class="head"><div class="t"><h1>' + esc(hd.title) + '</h1><p class="sub">' + esc(hd.sub) + '</p></div><div class="act">' + (hd.act || "") + "</div></div>" + pg.center();
    $right.className = "right" + (P.right === "open" ? "" : " closed");
    $right.innerHTML = P.right === "open" ? pg.right() + '<div class="rt-note">畫面只負責看。改資料的按鈕只會放進指令籃，貼給 Claude 才會套用。</div>' : "";
    $left.scrollTop = sc[0]; $center.scrollTop = sc[1]; $right.scrollTop = sc[2];
    if (fid) { var els = document.querySelectorAll("[data-act]"); for (var i = 0; i < els.length; i++) if (els[i].getAttribute("data-act") + "|" + (els[i].getAttribute("data-p") || "") === fid) { els[i].focus(); break; } }
    else if (was) { var e2 = document.getElementById(was); if (e2) e2.focus(); }
    document.title = hd.title + " · " + (FM.header_prefix || "Coding Factory") + ": " + D.project;
    if (S.scrollTo && r === "req") { var bx = document.getElementById("fbox-" + S.scrollTo); if (bx) { $center.scrollTop += bx.getBoundingClientRect().top - $center.getBoundingClientRect().top - ($center.querySelector(".fstep") ? $center.querySelector(".fstep").offsetHeight + 24 : 24); S.didScroll = true; } S.scrollTo = 0; }
    drawDrawer();
  }
  function drawDrawer() {
    if (!S.drawer) { $drawer.style.display = "none"; $drawer.innerHTML = ""; return; }
    $drawer.style.display = "flex";
    var ops = B.ops(), txt = ops.length ? B.prompt() : "";
    $drawer.innerHTML = '<header><h2>指令籃</h2>' + chip(ops.length + " 個操作") + (ops.length ? chip("約 " + Math.ceil(txt.length / 1024) + " KB") : "") + '<span class="sp"></span><button class="btn sm" ' + A("drawer") + ' aria-label="關閉指令籃">✕</button></header><div class="dbody">' +
      (B.swept ? '<div class="okbar">偵測到上一批已套用，指令籃已清空</div>' : "") + (ops.length > 0 && txt.length > 20480 ? '<div class="warnbar">內容超過 20KB，建議拆成兩批送出。</div>' : "") +
      (ops.length ? ops.map(function (o, i) { return '<div class="li"><div style="flex:1"><div class="sm13">' + esc(o._label || o.op) + '</div><div class="mono small mute">' + esc(o.op) + '</div></div><button class="btn sm" ' + A("rmop", i) + ' aria-label="移除這個操作">✕</button></div>'; }).join("") : '<div class="empty">空的。在畫面上按主按鈕，操作會先放在這裡。</div>') +
      (ops.length ? '<label class="fld">備註<input type="text" id="bnote" value="' + esc(B.state.note) + '"></label><label class="fld">衝突時（資料庫已被改過）<select id="bconf"><option value="skip"' + (B.state.on_conflict === "skip" ? " selected" : "") + ">略過該項並回報（建議）</option><option value=\"warn\"" + (B.state.on_conflict === "warn" ? " selected" : "") + ">仍套用並警告</option><option value=\"abort\"" + (B.state.on_conflict === "abort" ? " selected" : "") + ">整批中止</option></select></label><label class=\"fld\">貼給 Cowork 的內容（也可手動全選複製）<textarea id=\"bout\" readonly style=\"min-height:150px\" class=\"mono\">" + esc(txt) + "</textarea></label>" : "") + "</div>" +
      (ops.length ? "<footer><button class=\"btn pri\" " + A("copyprompt") + ">複製給 Cowork</button><button class=\"btn\" " + A("copyjson") + ">只複製 JSON</button><button class=\"btn\" " + A("clearb") + ">清空</button></footer>" : "") +
      '<div class="hint" style="padding:0 16px 12px">畫面是唯讀快照（rev ' + D.rev + "）。套用後請 Claude 重建畫面。</div>";
    var ta = $drawer.querySelector("#bout"); if (ta) ta.addEventListener("focus", function () { ta.select(); });
  }

  // ---------- 事件 ----------
  function selectItem(page, id, extra) { S.sel[page] = id; if (P.right !== "open") setP("right", "open"); if (extra) extra(); }
  function doCopy(t) { B.copy(t, function (ok) { if (ok) toast("已複製"); else { toast("無法自動複製，請在文字框全選複製"); var ta = document.getElementById("bout"); if (ta) { ta.value = t; ta.focus(); ta.select(); } } }); }
  var ACT = {
    // 外殼
    togLeft: function () { setP("left", P.left === "full" ? "rail" : "full"); },
    togRight: function () { setP("right", P.right === "open" ? "closed" : "open"); },
    focus: function () { if (focusOn()) { setP("left", "full"); setP("right", "open"); } else { setP("left", "rail"); setP("right", "closed"); } },
    drawer: function () { S.drawer = !S.drawer; },
    // 看板／時程（檢視設定）
    setStage: function (p, el) { setP("stage", el.value); }, setOwner: function (p, el) { setP("owner", el.value); }, setGroup: function (p) { setP("group", p); },
    togPct: function () { setP("showPct", !P.showPct); }, togSpec: function () { setP("showSpec", !P.showSpec); },
    setRange: function (p, el) { setP("tlRange", el.value); }, togPrereq: function () { setP("tlPrereq", !P.tlPrereq); }, togMine: function () { setP("tlMine", !P.tlMine); },
    setShift: function (p) { S.shift = p; },
    selTask: function (p) { selectItem(p[0], p[1]); },
    taskedit: function (p) { taskModal(p); }, newtask: newTaskModal,
    addop: function (p) { add(p[0], p[1]); },
    gohand: function (p) { setP("hScn", D.handoff.scenarios[p] ? p : "task"); },
    // DAG
    togDagStatus: function (p, el) { var o = Object.assign({}, P.dagStatus); o[p] = el.checked; setP("dagStatus", o); }, togCrit: function () { setP("dagCrit", !P.dagCrit); },
    setVer: function (p, el) { setP("dagVer", el.value); }, selFeat: function (p) { selectItem("dag", p); }, togCmp: function () { S.cmp = !S.cmp; },
    autolayout: function () { toast("座標由程式依層級與上游重心自動排列"); },
    restore: function (p) { add({ op: "dag.restore", to: p }, "還原到 " + p); },
    extend: function (p) { add({ op: "feature.add", title: S.newFeat || "（新子需求）", parents: [p] }, "延伸子需求：" + (S.newFeat || "（新子需求）")); S.newFeat = ""; },
    unlink: function (p) { add({ op: "feature.unlink", src: p[0], dst: p[1] }, "移除依賴 " + p[0] + " → " + p[1]); },
    link: function (p) { form("新增上游依賴 → " + p, [{ k: "src", label: "上游需求", type: "select", options: D.dag.features.filter(function (f) { return f.id !== p; }).map(function (f) { return { v: f.id, l: f.id + " " + f.title }; }) }], function (v) { add({ op: "feature.link", src: v.src, dst: p }, "新增依賴 " + v.src + " → " + p); }); },
    featstatus: function (p) { var f = byId(D.dag.features, p); form(p + " 狀態", [{ k: "status", label: "狀態", type: "select", options: ["todo", "draft", "doing", "review", "done"], value: f.status }], function (v) { if (v.status === f.status) return; add({ op: "feature.set", id: p, status: v.status, expect: { status: f.status } }, p + " 狀態 " + f.status + " → " + v.status); }); },
    featrm: function (p) { add({ op: "feature.remove", id: p }, "刪除需求 " + p); },
    addfeat: function () { form("新增 Feature", [{ k: "title", label: "標題" }, { k: "summary", label: "說明", type: "textarea" }, { k: "parents", label: "上游（逗號分隔，可留空）", ph: "F1-3" }], function (v) { if (!v.title) { toast("請填標題"); return false; } var o = { op: "feature.add", title: v.title }; if (v.summary) o.summary = v.summary; var ps = v.parents.split(/[,，\s]+/).filter(Boolean); if (ps.length) o.parents = ps; add(o, "新增需求 " + v.title); }); },
    sddstart: function (p) { add({ op: "sdd.start", feature: p }, "開始 " + p + " 的 SDD 訪談"); },
    // SDD
    pickopt: function (p) { S.sddAns = p; var i = document.getElementById("sddans"); if (i) { i.value = p; i.focus(); } },
    sddsend: function (p) { if (!p) return; var a = (document.getElementById("sddans").value || "").trim(); if (!a) return toast("請先輸入或選一個答案"); add({ op: "sdd.answer", session: p[0], seq: p[1], answer: a }, "Q" + p[1] + " → " + a); S.sddAns = ""; },
    sddskip: function (p) { if (p) add({ op: "sdd.skip", session: p[0], seq: p[1] }, "略過 Q" + p[1]); },
    askq: function (p) { form("新問題", [{ k: "q", label: "問題", type: "textarea" }], function (v) { if (!v.q) return false; add({ op: "sdd.ask", session: p, question: v.q }, "新問題：" + v.q); }); },
    skilllib: function () { var c = D.sdd.current; form("從技能庫加入", [{ k: "skill", label: "技能名稱", ph: "elephant-goldfish-doc-reviewer" }], function (v) { if (!v.skill) return false; add({ op: "sdd.skill", session: c.id, skill: v.skill, injected: 1 }, "注入 " + v.skill); }); },
    togPlan: function () { S.planPrev = !S.planPrev; },
    // Coding Factory
    gostep: function (p) { S.scrollTo = p; S.fsel = p; },
    selstep: function (p) { selectItem("req", p, function () { S.fsel = p; }); },
    setReq: function (p, el) { setP("req", el.value); S.fsel = 0; }, togFcol: function () { setP("fcollapse", !P.fcollapse); },
    newreq: function () { form("新增需求", [{ k: "title", label: "需求名稱" }, { k: "body", label: "需求內容（可先留空，之後在 Step 1 填）", type: "textarea" }], function (v) { if (!v.title) { toast("請填需求名稱"); return false; } var o = { op: "factory.req.add", title: v.title }; if (v.body) o.body = v.body; add(o, "新增需求 " + v.title); }); },
    fstart: function (p) { S.fsel = p[1]; add({ op: "factory.step.start", req: p[0], step: p[1] }, "開始 Step " + p[1]); },
    fdone: function (p) { add({ op: "factory.step.done", req: p[0], step: p[1] }, "完成 Step " + p[1]); },
    freopen: function (p) { S.fsel = p[1]; add({ op: "factory.step.reopen", req: p[0], step: p[1] }, "重新開啟 Step " + p[1]); },
    frun: function (p) { add({ op: "factory.step.run", req: p[0], step: p[1] }, "請 Claude：" + p[2]); },
    fskopen: function (p) { var k = p[0] + "_" + p[1]; S.fr.open[k] = !S.fr.open[k]; },
    fsktog: function (p, el) { var r = byId(FD.requirements, p[0]), k = p[0] + "_" + p[1], cur = (S.fr.sk[k] || stepOf(r, p[1]).skills).slice(), i = cur.indexOf(p[2]); if (el.checked && i < 0) cur.push(p[2]); if (!el.checked && i >= 0) cur.splice(i, 1); S.fr.sk[k] = cur; },
    fsksave: function (p) { var r = byId(FD.requirements, p[0]), k = p[0] + "_" + p[1], s = stepOf(r, p[1]), list = S.fr.sk[k] || s.skills; add({ op: "factory.step.skills", req: p[0], step: p[1], skills: list, expect: { skills: s.skills } }, "Step " + p[1] + " 技能：" + (list.join("、") || "（無）")); delete S.fr.sk[k]; },
    fsave: function (p) { var r = byId(FD.requirements, p[0]), s = stepOf(r, p[1]), t = S.fr.e[p[0] + "_" + p[1]]; if (t == null) t = r.docs[p[1]] || ""; if (!String(t).trim()) return toast("內容是空的"); add({ op: "factory.step.save", req: p[0], step: p[1], text: t, expect: { hash: s.hash } }, "存入 Step " + p[1] + " 文件"); delete S.fr.e[p[0] + "_" + p[1]]; },
    ffinal: function (p) { add({ op: "factory.step.save", req: p, step: 6, from: "spec" }, "用最新的 Spec 產生 Final Spec"); },
    fapprove: function (p) { var r = byId(FD.requirements, p[0]), o = { op: "factory.approve", req: p[0], gate: p[1] }; if (p[1] === "spec") o.expect = { hash: stepOf(r, 6).hash }; add(o, p[1] === "spec" ? "Approve Final Spec → 輸出到 Feature Map" : "Approve → 展開 Job Card 與 Timeline"); },
    fqapick: function (p) { S.fr.a[p[0] + "_" + p[1]] = p[2]; },
    fqaans: function (p) { var r = byId(FD.requirements, p[0]), q = byId(r.qa.map(function (x) { return { id: x.seq, q: x }; }), p[1]).q, a = (S.fr.a[p[0] + "_" + p[1]] != null ? S.fr.a[p[0] + "_" + p[1]] : (q.answer || "")).trim(); if (!a) return toast("請先輸入答案"); add({ op: "factory.qa.answer", req: p[0], seq: p[1], answer: a, expect: { answer: q.answer } }, "Q" + p[1] + " → " + a); delete S.fr.a[p[0] + "_" + p[1]]; },
    fqaskip: function (p) { add({ op: "factory.qa.skip", req: p[0], seq: p[1] }, "略過 Q" + p[1]); },
    fqaask: function (p) { form("新增問題", [{ k: "q", label: "問題", type: "textarea" }, { k: "opts", label: "選項（逗號分隔，可留空）" }, { k: "rec", label: "建議答案（可留空）" }], function (v) { if (!v.q) { toast("請填問題"); return false; } var o = { op: "factory.qa.ask", req: p, question: v.q }, ops = v.opts.split(/[,，]/).map(function (x) { return x.trim(); }).filter(Boolean); if (ops.length) o.options = ops; if (v.rec) o.recommend = v.rec; add(o, "新問題：" + v.q); }); },
    facnew: function (p) { form("新增驗收標準", [{ k: "kind", label: "類型", type: "select", options: [{ v: "functional", l: "功能面" }, { v: "system", l: "系統面" }] }, { k: "text", label: "驗收標準", type: "textarea" }], function (v) { if (!v.text) { toast("請填內容"); return false; } add({ op: "factory.ac.add", req: p, kind: v.kind, text: v.text }, "新增驗收標準：" + v.text); }); },
    facedit: function (p) { var r = byId(FD.requirements, p[0]), c = byId(r.criteria, p[1]); form("改 " + c.id, [{ k: "kind", label: "類型", type: "select", options: [{ v: "functional", l: "功能面" }, { v: "system", l: "系統面" }], value: c.kind }, { k: "text", label: "驗收標準", type: "textarea", value: c.text }], function (v) { var o = { op: "factory.ac.set", req: p[0], id: c.id, expect: {} }; if (v.text !== c.text) { o.text = v.text; o.expect.text = c.text; } if (v.kind !== c.kind) { o.kind = v.kind; o.expect.kind = c.kind; } if (!o.text && !o.kind) return; add(o, "改 " + c.id); }); },
    facset: function (p) { add({ op: "factory.ac.set", req: p[0], id: p[1], status: p[2], expect: { status: p[3] } }, p[1] + " → " + { confirmed: "已確認", dropped: "丟棄", proposed: "待確認" }[p[2]]); },
    facconfirm: function (p) { add({ op: "factory.ac.confirm", req: p, ids: "all" }, "確認全部驗收標準"); },
    frvset: function (p) { add({ op: "factory.review.set", req: p[0], id: p[1], status: p[2], expect: { status: p[3] } }, "建議 #" + p[1] + " → " + { adopted: "採納", dismissed: "略過", open: "待處理" }[p[2]]); },
    frvnew: function (p) { form("新增 review 建議", [{ k: "body", label: "建議", type: "textarea" }, { k: "sev", label: "程度", type: "select", options: [{ v: "must", l: "必改" }, { v: "should", l: "建議" }, { v: "nit", l: "小事" }], value: "should" }], function (v) { if (!v.body) { toast("請填建議"); return false; } add({ op: "factory.review.add", req: p, body: v.body, severity: v.sev, skill: "manual" }, "新增建議：" + v.body); }); },
    // 架構
    archnode: function (p) { S.archNode = S.archNode === p ? null : p; if (S.archNode && P.right !== "open") setP("right", "open"); },
    diff: function (p) { S.diff = p; if (p && P.right !== "open") setP("right", "open"); },
    addnode: function (p) { form("新增方塊", [{ k: "id", label: "編號" }, { k: "name", label: "名稱" }, { k: "descr", label: "說明" }, { k: "kind", label: "類型", type: "select", options: [{ v: "self", l: "自建" }, { v: "infra", l: "公司 infra" }, { v: "external", l: "外部" }] }, { k: "col", label: "欄（0 起）", type: "number", value: 0 }, { k: "y", label: "中心 y", type: "number", value: 300 }], function (v) { if (!v.id || !v.name) { toast("請填編號與名稱"); return false; } add({ op: "arch.node.add", diagram: p, id: v.id, name: v.name, descr: v.descr, kind: v.kind, col: +v.col, y: +v.y }, "新增方塊 " + v.name); }); },
    addedge: function (p) { var d = D.arch.diagrams[0], o = d.nodes.map(function (n) { return { v: n.id, l: n.id + " " + n.name }; }); form("新增箭頭", [{ k: "src", label: "從", type: "select", options: o }, { k: "dst", label: "到", type: "select", options: o }, { k: "label", label: "標籤（可留空）" }, { k: "style", label: "線型", type: "select", options: [{ v: "solid", l: "實線" }, { v: "dashed", l: "虛線" }] }], function (v) { if (v.src === v.dst) { toast("起點與終點相同"); return false; } add({ op: "arch.edge.add", diagram: p, src: v.src, dst: v.dst, label: v.label || null, style: v.style }, "新增箭頭 " + v.src + " → " + v.dst); }); },
    textnode: function (p) { var d = D.arch.diagrams[0], did = Array.isArray(p) ? p[0] : p, nid = Array.isArray(p) ? p[1] : S.archNode; if (!nid) return toast("先點選一個方塊"); var n = byId(d.nodes, nid); form("改方塊文字 " + nid, [{ k: "name", label: "名稱", value: n.name }, { k: "descr", label: "說明", value: n.descr || "" }], function (v) { add({ op: "arch.node.set", diagram: did, id: nid, name: v.name, descr: v.descr }, "改文字 " + nid); }); },
    redraw: function (p) { var d = D.arch.diagrams[0], sk = document.getElementById("redraw"), s = sk && sk.value !== "用技能重繪" ? sk.value : (d && d.skill) || "diagram-design"; add({ op: "arch.redraw", diagram: p || d.id, skill: s }, "請 Claude 用 " + s + " 重畫架構圖"); },
    upload: function (p, el) { toast("無法在唯讀畫面上傳。把檔案放進 arch/" + (p === "skill" ? "skills" : "reference") + "/，再請 Claude 登記"); el.value = ""; },
    infrasync: function () { form("同步 infra 目錄", [{ k: "file", label: "目錄檔路徑", value: "arch/reference/infra-catalog-next.json" }], function (v) { add({ op: "infra.sync", file: v.file }, "同步 " + v.file); }); },
    needclaude: function (p) { toast("「" + p + "」要由 Claude 在 Cowork 執行：請直接在聊天裡說"); },
    // Dreaming
    togJob: function (p) { var j = byId(D.dream.jobs, p); add({ op: "dream.job", id: p, enabled: j.enabled ? 0 : 1, expect: { enabled: j.enabled } }, (j.enabled ? "停用 " : "啟用 ") + p); },
    togScope: function (p, el) { var o = Object.assign({}, P.dreamScope); o[p] = el.checked; setP("dreamScope", o); },
    runall: function () { D.dream.jobs.forEach(function (j) { B.addOp({ op: "dream.run", job: j.id }, "請 Claude 跑 " + j.id); }); toast("已放進 " + D.dream.jobs.length + " 個執行請求"); },
    jobedit: function (p) { var j = byId(D.dream.jobs, p); form("編輯排程 " + p, [{ k: "cron", label: "排程（顯示用）", value: j.cron }], function (v) { if (v.cron === j.cron) return; add({ op: "dream.job", id: p, cron: v.cron, expect: { cron: j.cron } }, p + " 排程 → " + v.cron); }); },
    setRes: function (p, el) { S.resolution[p] = el.value; },
    approve: function (p) { if (p[1]) { var r = S.resolution[p[0]]; if (!r) return toast("這項與舊內容衝突，請先選處理方式"); return add({ op: "review.approve", id: p[0], resolution: r }, "核准 " + p[2] + "（" + r + "）"); } add({ op: "review.approve", id: p[0] }, "核准 " + p[2]); },
    reject: function (p) { form("退回 " + p[1], [{ k: "reason", label: "原因（可留空）" }], function (v) { var o = { op: "review.reject", id: p[0] }; if (v.reason) o.reason = v.reason; add(o, "退回 " + p[1]); }); },
    // 交接
    setScn: function (p) { setP("hScn", p); S.sent = false; },
    hitem: function (p) { var sc = D.handoff.scenarios[p[0]], ids = stagedIds(p[0], sc).slice(), i = ids.indexOf(p[1]); if (i >= 0) ids.splice(i, 1); else ids.push(p[1]); setStaged(p[0], ids); },
    hprev: function () { S.h.preview = !S.h.preview; },
    hsend: function (p) { add(p, "交接給 " + p.to + "：" + D.handoff.scenarios[P.hScn].label); S.sent = true; },
    copypk: function (p) { var o = byId(D.handoff.outbox_unacked.map(function (x) { return { id: x.file, text: x.text }; }), p); if (o) doCopy(o.text); },
    // 報告
    setAlgo: function (p) { setP("algo", p); }, togRem: function () { setP("showRem", !P.showRem); },
    // 指令籃
    rmop: function (p) { B.removeAt(p); }, clearb: function () { B.clear(); },
    copyprompt: function () { doCopy(B.prompt()); }, copyjson: function () { doCopy(B.json()); }
  };
  function run(el) { var f = ACT[el.getAttribute("data-act")], p = el.getAttribute("data-p"); if (!f) return; f(p ? JSON.parse(p) : undefined, el); if (!$over.querySelector(".modal")) draw(); }
  document.addEventListener("click", function (e) {
    var row = e.target.closest && e.target.closest(".trow[data-row]");
    var el = e.target; while (el && el !== document && !(el.getAttribute && el.getAttribute("data-act"))) el = el.parentNode;
    if (el && el !== document) { if (el.tagName === "SELECT" || (el.tagName === "INPUT" && el.type !== "button")) return; if (el.tagName === "A") { run(el); return; } return run(el); }
    if (row && !(e.target.closest && e.target.closest("a"))) { selectItem("timeline", row.getAttribute("data-row")); draw(); }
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
    if (bind && el.type !== "checkbox" && el.tagName !== "SELECT") { setBind(bind, el.value); var pv = document.getElementById("oppreview"); if (pv && bind === "newFeat") { var f = byId(D.dag.features, S.sel.dag); pv.textContent = opJson({ op: "feature.add", title: S.newFeat || "（新子需求）", parents: [f.id] }); } }
  });
  function setBind(path, v) { var p = path.split("."), o = S; for (var i = 0; i < p.length - 1; i++) o = o[p[i]]; o[p[p.length - 1]] = v; }
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && S.drawer && !$over.firstChild) { S.drawer = false; draw(); } });
  B.on(function () { if (!$over.querySelector(".modal")) draw(); });
  window.addEventListener("hashchange", function () { setP("page", route()); draw(); window.scrollTo(0, 0); if (!S.didScroll) $center.scrollTop = 0; S.didScroll = false; });
  draw();
})();
