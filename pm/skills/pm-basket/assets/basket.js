/* basket.js - the change basket: the view is read-only, every change goes into the basket first,
 * which produces a pm-changes/1 JSON. Claude reads it from the artifact's database, or it is pasted back into Cowork.
 * Rules:
 *  - Every click is one edit with its own id. The ops shown and sent are those edits merged (task.set fields merge, task.shift days
 *    add up, add/remove pairs cancel), so dragging a card twice leaves one task.set that keeps the earliest "expect".
 *  - Every task.set carries expect (the old values the view showed); if the database has changed since, the op is skipped and reported.
 *  - The basket lives in localStorage under pm:<project>:basket (falls back to memory) and survives reloads.
 *  - What leaves through batch() is a version: a batch_id and the ids of its edits. The same content keeps its batch_id. Newer content
 *    gets a new one, and "contains" names the earlier versions it repeats, so apply-batch can refuse it once one of those is applied.
 *  - When a version shows up as applied, its edits leave the basket; edits made after it stay.
 *  - Database copy: baskets/<project> in the artifact's db, when the page has one. Nothing is written before the stored copy has been
 *    read, and a cached or failed read writes nothing. Two copies are joined edit by edit, so no device overwrites another.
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

  var KEYS = { "task.set": ["id"], "task.shift": ["id"], "task.remove": ["id"], "dep.add": ["task", "after"], "dep.remove": ["task", "after"],
    "task.add": ["id", "title"],
    "feature.set": ["id"], "feature.remove": ["id"], "feature.add": ["title"], "feature.dep.add": ["feature", "after"], "feature.dep.remove": ["feature", "after"],
    "feature.tasks": ["id"],
    "advice.adopt": ["id"], "arch.reassess": [], "arch.design": [], "arch.redraw": ["diagram"], "view.refresh": [], "report.refresh": [],
    "infra.apply": [], "infra.dismiss": [], "asset.set": ["id"], "spec.expand": ["spec"], "spec.sync": [],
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

  var FIELDS = { "task.set": 1, "feature.set": 1, "asset.set": 1 };      // ops made of single fields, each with its own expect
  function isField(k) { return k !== "op" && k !== "id" && k !== "expect" && k.charAt(0) !== "_"; }
  function clone(x) { return JSON.parse(JSON.stringify(x)); }
  function plain(o) { var c = {}; for (var k in o) if (k.charAt(0) !== "_") c[k] = clone(o[k]); return c; }

  // merge one edit into the list of ops L; returns "added" | "merged" | "cancelled"
  function mergeOp(L, edit) {
    var o = clone(edit.op), i, k, res = "added";
    o._label = edit.label || o.op; o._ids = [edit.id];
    for (i = L.length - 1; i >= 0; i--) {
      if (opposite(o, L[i])) { L.splice(i, 1); return "cancelled"; }
    }
    for (i = 0; i < L.length; i++) {
      if (!sameTarget(o, L[i])) continue;
      var cur = L[i];
      if (FIELDS[o.op]) {
        var exp = cur.expect || {};
        for (k in (o.expect || {})) if (!(k in exp)) exp[k] = o.expect[k];       // keep the earliest old value seen
        for (k in o) if (isField(k)) cur[k] = o[k];
        if (Object.keys(exp).length) cur.expect = exp;
        cur._label = o._label;
      } else if (o.op === "task.shift") {
        cur.days = (cur.days || 0) + (o.days || 0); cur._label = edit.label || cur._label;
      } else {
        o._ids = cur._ids.concat(o._ids); L[i] = o;
      }
      if (L[i] === cur) cur._ids.push(edit.id);
      res = "merged"; break;
    }
    if (res === "added") { L.push(o); i = L.length - 1; }
    o = L[i];
    if (FIELDS[o.op] && o.expect) {                // a field that is back at its old value is no change
      for (k in o.expect) if (k in o && o[k] === o.expect[k]) { delete o[k]; delete o.expect[k]; }
      if (!Object.keys(o).some(isField)) L.splice(i, 1);
    } else if (o.op === "task.shift" && !o.days) L.splice(i, 1);
    return res;
  }
  function fold(edits) { var L = []; edits.forEach(function (e) { mergeOp(L, e); }); return L; }

  // ---------- state: { batch_id, ops, note, on_conflict, opt_at, edits, gone, versions } ----------
  var VERSIONS_MAX = 60, GONE_MAX = 1000;
  function blank() { return { batch_id: null, ops: [], note: "", on_conflict: "skip", opt_at: 0, edits: [], gone: [], versions: [] }; }
  function rid() { return Math.random().toString(36).slice(2, 10); }
  function byTime(a, b) { return a.at - b.at || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0); }
  function content(st) { return JSON.stringify([st.edits.map(function (e) { return e.id + "." + (e.rev || 0); }), st.note, st.on_conflict]); }
  function byBatch(list, id) { return list.filter(function (v) { return v.batch_id === id; })[0]; }
  function drop(st, ids) {                         // taken out for good: a copy that still has these edits does not bring them back
    st.edits = st.edits.filter(function (e) { return ids.indexOf(e.id) < 0; });
    st.gone = st.gone.concat(ids.filter(function (i) { return st.gone.indexOf(i) < 0; })).slice(-GONE_MAX);
  }
  function settle(st) {                            // after any change to edits / note / on_conflict
    st.edits.sort(byTime); st.ops = fold(st.edits);
    var v = st.batch_id && byBatch(st.versions, st.batch_id);
    if (!v || v.content !== content(st)) st.batch_id = null;
    return st;
  }
  // a stored or older state -> the current shape
  function read(raw) {
    var st = blank(), k;
    if (!raw) return st;
    for (k in st) if (raw[k] !== undefined && raw[k] !== null) st[k] = clone(raw[k]);
    if (!raw.edits) {                              // saved by the page before edits had ids
      st.edits = (raw.ops || []).map(function (o, i) { return { id: (raw.batch_id || rid()) + ":" + i, at: i, op: plain(o), label: o._label }; });
      if (raw.batch_id) st.versions = [{ batch_id: raw.batch_id, ids: st.edits.map(function (e) { return e.id; }), content: content(st) }];
    }
    return settle(st);
  }
  // both copies together: all edits, minus what either side took out
  function join(a, b) {
    var st = blank(), opt = b.opt_at > a.opt_at ? b : a, seen = {};
    st.gone = a.gone.concat(b.gone.filter(function (i) { return a.gone.indexOf(i) < 0; })).slice(-GONE_MAX);
    a.edits.concat(b.edits).forEach(function (e) { if (!seen[e.id] || (e.rev || 0) > (seen[e.id].rev || 0)) seen[e.id] = e; });
    st.edits = Object.keys(seen).filter(function (i) { return st.gone.indexOf(i) < 0; }).map(function (i) { return clone(seen[i]); });
    st.versions = a.versions.concat(b.versions.filter(function (v) { return !byBatch(a.versions, v.batch_id); }));
    st.versions.sort(function (x, y) { return x.batch_id < y.batch_id ? -1 : 1; }); st.versions = st.versions.slice(-VERSIONS_MAX);
    st.note = opt.note; st.on_conflict = opt.on_conflict; st.opt_at = opt.opt_at;
    settle(st);
    [b, a].forEach(function (x) { if (x.batch_id && byBatch(st.versions, x.batch_id) && content(x) === content(st)) st.batch_id = x.batch_id; });
    return st;
  }
  // Take the edits of applied versions out. What stays was made later, so it now expects the values that were applied. Returns true if anything left.
  function sweep(st, applied) {
    var hit = false;
    st.versions.forEach(function (v) {
      if (applied.indexOf(v.batch_id) < 0) return;
      var mine = st.edits.filter(function (e) { return v.ids.indexOf(e.id) >= 0; }), was;
      if (!mine.length) return;
      hit = true; was = fold(mine);
      drop(st, mine.map(function (e) { return e.id; }));
      st.edits.forEach(function (e) {
        was.forEach(function (w) {
          var k, x = e.op.expect;
          if (!x || w.id !== e.op.id) return;
          if (e.op.op === "task.shift") { delete e.op.expect; e.rev = (e.rev || 0) + 1; return; }      // the dates it expected have moved
          if (!sameTarget(w, e.op)) return;
          for (k in x) if (k in w && x[k] !== w[k]) { x[k] = w[k]; e.rev = (e.rev || 0) + 1; }
        });
      });
    });
    if (hit && !st.edits.length) { st.note = ""; st.on_conflict = "skip"; st.opt_at++; }
    if (hit) settle(st);
    return hit;
  }

  function Basket(meta) {
    this.meta = meta || {};                       // {id, db_name, rev, applied_batches}
    this.key = "pm:" + (this.meta.project || this.meta.db_name || "db") + ":basket";   // same prefix as prefs / seen / notes
    this.listeners = [];
    this.sync = { state: "local", at: null };     // connecting | saving | saved | local (= only in this browser)
    this.load();
    this.sweepApplied();
  }
  var P = Basket.prototype;

  P.load = function () {
    var raw = store.get(this.key), st = null;
    try { st = raw ? JSON.parse(raw) : null; } catch (e) { st = null; }
    this.state = read(st && st.ops ? st : null);
  };
  P.keep = function () { store.set(this.key, JSON.stringify(this.state)); };
  P.save = function () { settle(this.state); this.keep(); this.emit("change"); this.queue(); };
  P.on = function (fn) { this.listeners.push(fn); };
  P.emit = function (what) { var s = this; this.listeners.forEach(function (f) { try { f(what, s); } catch (e) { /* ignore */ } }); };
  P.count = function () { return this.state.ops.length; };
  P.ops = function () { return this.state.ops; };

  // batch already applied (its id is in applied_batches) -> take it out of the basket so it cannot be applied twice
  P.sweepApplied = function () {
    if (sweep(this.state, this.meta.applied_batches || [])) { this.swept = true; this.save(); }
  };

  // add an operation; returns "added" | "merged" | "cancelled"
  P.addOp = function (op, label) {
    var st = this.state, last = st.edits[st.edits.length - 1], e = { id: rid(), at: Math.max(Date.now(), last ? last.at + 1 : 0), op: plain(op), label: label || op._label || op.op };
    var res = mergeOp(clone(st.ops), e);
    st.edits.push(e); this.save();
    return res;
  };
  P.removeAt = function (i) { drop(this.state, this.state.ops[i]._ids); this.save(); };
  P.option = function (k, v) { this.state[k] = v; this.state.opt_at = Math.max(Date.now(), this.state.opt_at + 1); this.save(); };
  P.clear = function () { drop(this.state, this.state.edits.map(function (e) { return e.id; })); this.state.note = ""; this.option("on_conflict", "skip"); };
  P.setNote = function (n) { this.option("note", n); };
  P.setConflict = function (m) { this.option("on_conflict", m); };

  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function newBatchId() {
    var d = new Date(), r = Math.random().toString(36).slice(2, 6);
    return "B-" + d.getFullYear() + pad(d.getMonth() + 1) + pad(d.getDate()) + "-" + pad(d.getHours()) + pad(d.getMinutes()) + pad(d.getSeconds()) + "-" + r;
  }

  // Build pm-changes/1. The same content keeps its batch_id, so copying twice never becomes a new batch (apply is idempotent).
  P.batch = function () {
    var st = this.state, live = st.edits.map(function (e) { return e.id; }), out, earlier;
    if (!st.batch_id) {
      st.batch_id = newBatchId();
      st.versions.push({ batch_id: st.batch_id, ids: live, content: content(st) }); st.versions = st.versions.slice(-VERSIONS_MAX);
      this.keep();
    }
    out = {
      format: "pm-changes/1", project: this.meta.id, batch_id: st.batch_id, base_rev: this.meta.rev, note: st.note || "built from the view basket",
      on_conflict: st.on_conflict, ops: st.ops.map(plain)
    };
    earlier = st.versions.filter(function (v) { return v.batch_id !== st.batch_id && v.ids.some(function (i) { return live.indexOf(i) >= 0; }); });
    if (earlier.length) out.contains = earlier.map(function (v) { return v.batch_id; });
    return out;
  };
  P.json = function () { return JSON.stringify(this.batch(), null, 2); };
  // the whole text to paste into Cowork
  P.prompt = function () {
    var hasR = this.state.ops.some(function (o) { return /^(spec\.expand|view\.refresh|report\.refresh|arch\.reassess|arch\.redraw|arch\.design|request\.design|request\.review|request\.finish)$/.test(o.op); });
    return "Please apply the pm-changes/1 below with pm-crud's apply-batch (python pm/project.py run " + this.meta.id + " crud apply-batch, JSON on stdin). " +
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

  // ---------- database copy: one document per project, baskets/<project> ----------
  //   { version, saved_at, batch: <complete pm-changes/1, or null when empty>, page: <the state above, without ops> }
  var DELAY = 600, SLOW = 10000, FINAL = ["invalid_argument", "transform_error", "quota_exceeded", "revoked", "not_granted", "capability_disabled", "capability_removed"];
  P.setSync = function (state) { if (state === "saved") this.sync.at = new Date(); this.sync.state = state; this.emit("sync"); };
  P.document = function () {
    var b = this.batch(), page = clone(this.state);
    delete page.ops;
    return clone({ version: b.batch_id, saved_at: new Date().toISOString(), batch: b.ops.length ? b : null, page: page });
  };
  function fromDocument(d) { return read(d.page && d.page.edits ? d.page : d.batch); }

  // Start once per basket. Without a database (Cowork, a file on disk, a reader who may not write) the basket stays in this browser.
  P.connect = function () {
    var s = this, c = global.claude;
    if (this.started) return;
    if (!c && global.document && global.document.readyState !== "complete") { global.addEventListener("load", function () { s.connect(); }, { once: true }); return; }
    this.started = true;
    if (!this.meta.id || !c || typeof c.use !== "function") return;
    this.setSync("connecting");
    this.slow = setTimeout(function () { if (!s.ready) s.setSync("local"); }, SLOW);
    Promise.resolve().then(function () { return c.use("db"); }).then(function (db) {
      if (!db) { clearTimeout(s.slow); s.setSync("local"); return; }
      s.ref = db.doc("baskets/" + s.meta.id);
      s.listen(3);
    }).catch(function () { clearTimeout(s.slow); s.setSync("local"); });
  };
  P.listen = function (tries) {
    var s = this;
    this.ref.onSnapshot(function (snap) {
      var m = snap.metadata || {};
      if (m.fromCache || m.hasPendingWrites) return;         // not confirmed by the database: may be old, so never act on it
      clearTimeout(s.slow); s.ready = true;
      s.receive(snap.exists ? snap.data() : null);
    }, function (e) {
      clearTimeout(s.slow); s.ready = false; s.setSync("local");
      if (tries > 0 && e && e.code === "unavailable") setTimeout(function () { s.listen(tries - 1); }, 5000);
    });
  };

  // The stored copy arrived (null = none yet): join it with this browser's basket and write only if the stored one lacks something.
  P.receive = function (d) {
    var st = this.state, there = fromDocument(d || {}), all = join(st, there), before = content(st), lacks;
    if (sweep(all, this.meta.applied_batches || [])) this.swept = true;
    lacks = content(all) !== content(there) || all.versions.some(function (v) { return !byBatch(there.versions, v.batch_id); });
    this.state = all;
    if (d || all.edits.length) this.keep();
    if (content(all) !== before) this.emit("remote");
    if (lacks) this.push(); else if (!this.writing) this.setSync("saved");
  };
  P.queue = function () {                                    // one write per pause, not one per click
    var s = this;
    if (!this.ready) return;
    this.tries = 0; this.setSync("saving");
    clearTimeout(this.timer); this.timer = setTimeout(function () { s.push(); }, DELAY);
  };
  P.flush = function () { if (this.timer) this.push(); };
  P.push = function () {
    var s = this, body;
    clearTimeout(this.timer); this.timer = null;
    if (!this.ready) return;
    if (this.writing) { this.again = true; return; }         // one write at a time per document
    body = this.document(); this.writing = true; this.again = false; this.setSync("saving");
    Promise.resolve().then(function () { return s.ref.set(body); }).then(function () {
      s.writing = false; s.tries = 0;
      if (s.again || s.state.batch_id !== body.version) s.push(); else s.setSync("saved");
    }, function (e) {
      s.writing = false; s.tries = (s.tries || 0) + 1; s.setSync("local");
      if (s.tries < 6 && !(e && FINAL.indexOf(e.code) >= 0)) { clearTimeout(s.timer); s.timer = setTimeout(function () { s.push(); }, 1000 * Math.pow(2, s.tries)); }
    });
  };

  Basket.store = store;                       // lets the view store prefs / seen / notes (same try/catch and memory fallback)
  Basket.persistent = persistent;             // false = localStorage is unavailable, so the view must say "not saved this time"
  global.PMBasket = Basket;
})(typeof window !== "undefined" ? window : globalThis);
