/* basket.js - the change basket: the view is read-only, every change goes into the basket first,
 * which produces a pm-changes/1 JSON to paste back into Cowork.
 * Rules:
 *  - Repeated operations on the same target are merged (task.set fields merge, task.shift days add up, add/remove pairs cancel).
 *    Dragging a card twice therefore leaves one task.set that keeps the earliest "expect".
 *  - Every task.set carries expect (the old values the view showed); if the database has changed since, the op is skipped and reported.
 *  - The basket lives in localStorage under pm:<project>:basket (falls back to memory) and survives reloads;
 *    it is cleared automatically once its batch shows up as applied.
 */
(function (global) {
  "use strict";
  var mem = {};
  var persistent = (function () { try { global.localStorage.setItem("__t", "1"); global.localStorage.removeItem("__t"); return true; } catch (e) { return false; } })();
  var store = {
    get: function (k) { try { var v = global.localStorage.getItem(k); return v === null ? (mem[k] || null) : v; } catch (e) { return mem[k] || null; } },
    set: function (k, v) { mem[k] = v; try { global.localStorage.setItem(k, v); } catch (e) { /* ignore */ } },
    del: function (k) { delete mem[k]; try { global.localStorage.removeItem(k); } catch (e) { /* ignore */ } }
  };

  function Basket(meta) {
    this.meta = meta || {};                       // {db_name, rev, applied_batches}
    this.key = "pm:" + (this.meta.project || this.meta.db_name || "db") + ":basket";   // same prefix as prefs / seen / notes
    this.listeners = [];
    this.load();
    this.sweepApplied();
  }
  var P = Basket.prototype;

  P.load = function () {
    var raw = store.get(this.key), st = null;
    try { st = raw ? JSON.parse(raw) : null; } catch (e) { st = null; }
    this.state = st && st.ops ? st : { batch_id: null, ops: [], note: "", on_conflict: "skip" };
  };
  P.save = function () { store.set(this.key, JSON.stringify(this.state)); this.emit(); };
  P.on = function (fn) { this.listeners.push(fn); };
  P.emit = function () { var s = this; this.listeners.forEach(function (f) { try { f(s); } catch (e) { /* ignore */ } }); };
  P.count = function () { return this.state.ops.length; };
  P.ops = function () { return this.state.ops; };

  // batch already applied (same id in applied_batches) -> clear the basket so it cannot be applied twice
  P.sweepApplied = function () {
    var done = this.meta.applied_batches || [];
    if (this.state.batch_id && done.indexOf(this.state.batch_id) >= 0) {
      this.state = { batch_id: null, ops: [], note: "", on_conflict: "skip" };
      this.save();
      this.swept = true;
    }
  };

  var KEYS = { "task.set": ["id"], "task.shift": ["id"], "task.remove": ["id"], "dep.add": ["task", "after"], "dep.remove": ["task", "after"],
    "task.add": ["id", "title"],
    "feature.set": ["id"], "feature.remove": ["id"], "feature.add": ["title"], "feature.dep.add": ["feature", "after"], "feature.dep.remove": ["feature", "after"],
    "feature.tasks": ["id"],
    "request.start": ["title"], "request.review": ["request"], "request.design": ["request"], "request.skill": ["request", "role"],
    "request.proposal": ["request", "temp_id"], "request.finish": ["request"], "request.set": ["id"], "finding.set": ["id"],
    "advice.adopt": ["id"], "arch.reassess": [], "arch.design": [], "arch.redraw": ["diagram"], "view.refresh": [], "report.refresh": [],
    "infra.apply": [], "infra.dismiss": [], "asset.set": ["id"], "spec.expand": ["spec"], "spec.sync": [], "handoff.commit": ["to"],
    "handoff.confirm": ["id"] };
  function sameTarget(a, b) {
    if (a.op !== b.op) return false;
    if (a.op === "asset.select") {                 // one drawing skill / one design skill at a time: the later choice replaces the earlier one
      return a.kind !== "reference" ? a.kind === b.kind : a.id === b.id;
    }
    var keys = KEYS[a.op];
    if (!keys) return false;
    return keys.every(function (k) { return JSON.stringify(a[k]) === JSON.stringify(b[k]); });
  }
  var OPPOSITE = { "dep.add": "dep.remove", "dep.remove": "dep.add", "feature.dep.add": "feature.dep.remove", "feature.dep.remove": "feature.dep.add" };
  function opposite(a, b) {
    if (OPPOSITE[a.op] !== b.op) return false;
    var ks = a.op.indexOf("feature.") === 0 ? ["feature", "after"] : ["task", "after"];
    return ks.every(function (k) { return a[k] === b[k]; });
  }

  // add an operation; returns "added" | "merged" | "cancelled"
  P.addOp = function (op, label) {
    var o = JSON.parse(JSON.stringify(op)), L = this.state.ops, i, res = "added";
    o._label = label || o._label || o.op;
    for (i = L.length - 1; i >= 0; i--) {
      if (opposite(o, L[i])) { L.splice(i, 1); this.save(); return "cancelled"; }
    }
    for (i = 0; i < L.length; i++) {
      if (!sameTarget(o, L[i])) continue;
      var cur = L[i];
      if (o.op === "task.set" || o.op === "feature.set" || o.op === "asset.set" || o.op === "request.set" || o.op === "finding.set") {
        var exp = cur.expect || {}, k;
        for (k in (o.expect || {})) if (!(k in exp)) exp[k] = o.expect[k];       // keep the earliest old value seen
        for (k in o) if (k !== "expect" && k !== "_label") cur[k] = o[k];
        if (Object.keys(exp).length) cur.expect = exp;
        cur._label = o._label;
      } else if (o.op === "task.shift") {
        cur.days = (cur.days || 0) + (o.days || 0);
        if (!cur.days) L.splice(i, 1); else cur._label = label || cur._label;
      } else {
        L[i] = o;
      }
      res = "merged"; break;
    }
    if (res === "added") L.push(o);
    this.save();
    return res;
  };
  P.removeAt = function (i) { this.state.ops.splice(i, 1); this.save(); };
  P.clear = function () { this.state = { batch_id: null, ops: [], note: "", on_conflict: "skip" }; this.save(); };
  P.setNote = function (n) { this.state.note = n; store.set(this.key, JSON.stringify(this.state)); };
  P.setConflict = function (m) { this.state.on_conflict = m; this.save(); };

  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function newBatchId() {
    var d = new Date(), r = Math.random().toString(36).slice(2, 6);
    return "B-" + d.getFullYear() + pad(d.getMonth() + 1) + pad(d.getDate()) + "-" + pad(d.getHours()) + pad(d.getMinutes()) + pad(d.getSeconds()) + "-" + r;
  }

  // Build pm-changes/1. batch_id is fixed after the first build, so copying twice never becomes a new batch (apply is idempotent).
  P.batch = function () {
    if (!this.state.batch_id) { this.state.batch_id = newBatchId(); store.set(this.key, JSON.stringify(this.state)); }
    return {
      format: "pm-changes/1", batch_id: this.state.batch_id, base_rev: this.meta.rev, note: this.state.note || "built from the view basket",
      on_conflict: this.state.on_conflict, ops: this.state.ops.map(function (o) { var c = {}; for (var k in o) if (k !== "_label") c[k] = o[k]; return c; })
    };
  };
  P.json = function () { return JSON.stringify(this.batch(), null, 2); };
  // the whole text to paste into Cowork
  P.prompt = function () {
    var hasR = this.state.ops.some(function (o) { return /^(spec\.expand|view\.refresh|report\.refresh|handoff\.commit|arch\.reassess|arch\.redraw|arch\.design|request\.design|request\.review|request\.finish)$/.test(o.op); });
    return "Please apply the pm-changes/1 below with pm-crud's apply-batch (python pm/skills/pm-crud/scripts/crud.py apply-batch, JSON on stdin). " +
      "When done, report what actually changed, any skipped conflicts, and agent_todo" + (hasR ? ", then carry out the R-type work in agent_todo and finally rebuild the view (view.refresh) and republish the artifact" : "") + ".\n\n```json\n" + this.json() + "\n```";
  };

  // Copy: only call inside a click event. When the clipboard is unavailable it reports false and the view shows a text box to select manually.
  P.copy = function (text, done) {
    var ok = false;
    try {
      if (global.navigator && global.navigator.clipboard && global.navigator.clipboard.writeText) {
        global.navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(false); });
        return;
      }
    } catch (e) { ok = false; }
    done(ok);
  };

  Basket.store = store;                       // lets the view store prefs / seen / notes (same try/catch and memory fallback)
  Basket.persistent = persistent;             // false = localStorage is unavailable, so the view must say "not saved this time"
  global.PMBasket = Basket;
})(typeof window !== "undefined" ? window : globalThis);
