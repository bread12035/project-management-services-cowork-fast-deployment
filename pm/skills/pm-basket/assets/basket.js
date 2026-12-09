/* basket.js — 指令籃：畫面唯讀，所有修改先放進籃子，產生 pm-changes/1 JSON，貼回 Cowork 套用。
 * 規則：
 *  - 同一項目的重複操作會合併（task.set 欄位合併、task.shift 天數相加、link/unlink 互相抵銷）。
 *  - 每個 task.set 都帶 expect（畫面上看到的舊值），套用時若資料庫已變動會被跳過並回報衝突。
 *  - 籃子存在 localStorage 的 pm:<project>:basket（失敗時退回記憶體），重新整理不會消失；偵測到 batch 已套用就自動清空。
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
    this.key = "pm:" + (this.meta.project || this.meta.db_name || "db") + ":basket";   // 與 prefs／seen／notes 同一個前綴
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

  // 已套用的 batch（資料庫 applied_batches 內有同 id）→ 清掉籃子，避免重複套用
  P.sweepApplied = function () {
    var done = this.meta.applied_batches || [];
    if (this.state.batch_id && done.indexOf(this.state.batch_id) >= 0) {
      this.state = { batch_id: null, ops: [], note: "", on_conflict: "skip" };
      this.save();
      this.swept = true;
    }
  };

  function sameTarget(a, b) {
    if (a.op !== b.op) return false;
    var keys = { "task.set": ["id"], "task.shift": ["id"], "task.remove": ["id"], "dep.add": ["task", "after"], "dep.remove": ["task", "after"],
      "feature.set": ["id"], "feature.link": ["src", "dst"], "feature.unlink": ["src", "dst"], "feature.remove": ["id"],
      "sdd.answer": ["session", "seq"], "sdd.skip": ["session", "seq"], "sdd.proposal": ["session", "temp_id"], "sdd.finish": ["session"],
      "review.approve": ["id"], "review.reject": ["id"], "domain.approve": ["id"], "advice.adopt": ["id"],
      "arch.reassess": [], "view.refresh": [], "report.refresh": [], "infra.apply": [], "infra.dismiss": [], "dag.commit": [],
      "dream.run": ["job"], "dream.job": ["id"], "asset.set": ["id"], "spec.expand": ["spec"], "spec.sync": [], "handoff.commit": ["to"],
      "sdd.start": ["feature"], "factory.req.add": ["title"], "factory.req.set": ["id"], "factory.step.start": ["req", "step"], "factory.step.reopen": ["req", "step"], "factory.step.done": ["req", "step"],
      "factory.step.run": ["req", "step"], "factory.step.skills": ["req", "step"], "factory.step.save": ["req", "step"], "factory.qa.answer": ["req", "seq"], "factory.qa.skip": ["req", "seq"],
      "factory.qa.ask": ["req", "question"], "factory.ac.add": ["req", "text"], "factory.ac.set": ["req", "id"], "factory.ac.confirm": ["req"], "factory.ac.remove": ["req", "id"],
      "factory.review.set": ["req", "id"], "factory.review.add": ["req", "body"], "factory.approve": ["req", "gate"], "arch.redraw": ["diagram"], "dag.tag": ["name"], "dag.restore": [], "handoff.confirm": ["id"] }[a.op];
    if (!keys) return false;
    return keys.every(function (k) { return JSON.stringify(a[k]) === JSON.stringify(b[k]); });
  }
  function opposite(a, b) {
    var pair = { "dep.add": "dep.remove", "dep.remove": "dep.add", "feature.link": "feature.unlink", "feature.unlink": "feature.link" }[a.op];
    if (pair !== b.op) return false;
    var ks = a.op.indexOf("dep.") === 0 ? ["task", "after"] : ["src", "dst"];
    return ks.every(function (k) { return a[k] === b[k]; });
  }

  // 加入一個操作；回傳 "added" | "merged" | "cancelled"
  P.addOp = function (op, label) {
    var o = JSON.parse(JSON.stringify(op)), L = this.state.ops, i, res = "added";
    o._label = label || o._label || o.op;
    for (i = L.length - 1; i >= 0; i--) {
      if (opposite(o, L[i])) { L.splice(i, 1); this.save(); return "cancelled"; }
    }
    for (i = 0; i < L.length; i++) {
      if (!sameTarget(o, L[i])) continue;
      var cur = L[i];
      if (o.op === "task.set" || o.op === "feature.set" || o.op === "asset.set" || o.op === "dream.job" || o.op === "factory.ac.set" || o.op === "factory.review.set" || o.op === "factory.req.set") {
        var exp = cur.expect || {}, k;
        for (k in (o.expect || {})) if (!(k in exp)) exp[k] = o.expect[k];       // 保留最早看到的舊值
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

  // 產生 pm-changes/1。batch_id 在第一次產生後固定，重複複製不會變成新的 batch（apply 是冪等的）。
  P.batch = function () {
    if (!this.state.batch_id) { this.state.batch_id = newBatchId(); store.set(this.key, JSON.stringify(this.state)); }
    return {
      format: "pm-changes/1", batch_id: this.state.batch_id, base_rev: this.meta.rev, note: this.state.note || "從畫面指令籃產生",
      on_conflict: this.state.on_conflict, ops: this.state.ops.map(function (o) { var c = {}; for (var k in o) if (k !== "_label") c[k] = o[k]; return c; })
    };
  };
  P.json = function () { return JSON.stringify(this.batch(), null, 2); };
  // 貼給 Cowork 的整段文字
  P.prompt = function () {
    var hasR = this.state.ops.some(function (o) { return /^(spec\.expand|view\.refresh|report\.refresh|handoff\.commit|dream\.run|arch\.reassess|arch\.redraw|factory\.step\.(start|run|reopen)|factory\.approve|factory\.req\.add)$/.test(o.op); });
    var fac = this.state.ops.some(function (o) { return /^factory\./.test(o.op); });
    return "請用 pm-crud 的 apply-batch 套用下面這份 pm-changes/1（用 python pm/skills/pm-crud/scripts/crud.py apply-batch，stdin 傳入）。" +
      "套用完回報：實際改了什麼、被跳過的衝突、agent_todo" + (hasR ? "，並完成 agent_todo 裡的 R 類工作，最後重建畫面（view.refresh）" : "") +
      (fac ? "。其中有 Coding Factory 步驟的操作，agent_todo 的做法請讀 pm/skills/pm-factory/SKILL.md，並更新同一個 artifact" : "") + "。\n\n```json\n" + this.json() + "\n```";
  };

  // 複製：只在點擊事件中呼叫。clipboard 不可用時回傳 false，由畫面顯示可手動全選的文字框。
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

  Basket.store = store;                       // 給畫面存 prefs／seen／notes（同一套 try/catch 與記憶體備援）
  Basket.persistent = persistent;             // false＝localStorage 不可用，畫面要顯示「本次不保存」
  global.PMBasket = Basket;
})(typeof window !== "undefined" ? window : globalThis);
