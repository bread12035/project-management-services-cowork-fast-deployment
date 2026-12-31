/* basket_db.js: the basket against a fake artifact database (called by run_all.py; needs node only, no browser).
 * Usage: node basket_db.js <basket.js> [seed]
 * Each device is its own copy of basket.js with its own localStorage; all of them share one Server. Time is simulated. */
const fs = require("fs");
const src = fs.readFileSync(process.argv[2], "utf8");
const fails = [];
const check = (c, msg) => { if (!c) { fails.push(msg); console.log("  x " + msg); } else console.log("  ok " + msg); };
const eq = (a, b, msg) => check(JSON.stringify(a) === JSON.stringify(b), msg + (JSON.stringify(a) === JSON.stringify(b) ? "" : ": " + JSON.stringify(a) + " != " + JSON.stringify(b)));

// ---------- simulated time and seeded random numbers, so a run always gives the same result ----------
const SEED = +(process.argv[3] || 1);
let rs = SEED * 48271 % 2147483647;
const random = () => (rs = rs * 48271 % 2147483647) / 2147483647;
const START = Date.UTC(2026, 11, 7);
class FakeDate extends Date { constructor(...a) { super(...(a.length ? a : [START + now])); } static now() { return START + now; } }
const FakeMath = Object.create(Math, { random: { value: random } });
let now = 0, seq = 0, timers = [];
const setT = (f, ms) => { const t = { at: now + (ms || 0), n: seq++, f }; timers.push(t); return t; };
const clearT = (t) => { timers = timers.filter((x) => x !== t); };
const micro = () => new Promise((r) => setImmediate(r));
async function run(ms) {
  const end = now + ms;
  for (;;) {
    await micro();
    timers.sort((a, b) => a.at - b.at || a.n - b.n);
    if (!timers.length || timers[0].at > end) break;
    const t = timers.shift(); now = t.at; t.f();
  }
  now = end;
}

class Server {
  constructor() { this.docs = {}; this.subs = []; this.writes = 0; this.lag = () => 50; this.failSet = null; this.up = true; }
  snap(path, meta) { const d = this.docs[path]; return { exists: d !== undefined, data: () => (d === undefined ? undefined : JSON.parse(d)), metadata: Object.assign({ fromCache: false, hasPendingWrites: false }, meta) }; }
  tell(path) { this.subs.filter((s) => s.path === path && !s.dead).forEach((s) => { const sn = this.snap(path); setT(() => { if (this.up) s.next(sn); }, this.lag()); }); }
  db() {
    const S = this;
    return { doc: (path) => ({
      onSnapshot(next, error) { const s = { path, next, error }; S.subs.push(s); if (S.cached) { const c = S.cached; setT(() => next(c), 1); } if (S.up) { const sn = S.snap(path); setT(() => next(S.up ? S.snap(path) : sn), S.lag()); } return () => { s.dead = true; }; },
      set(body) { const text = JSON.stringify(body); return new Promise((ok, no) => {
        const f = S.failSet;
        setT(() => {
          if (f && f.lose) { S.docs[path] = text; S.tell(path); return no({ code: "unavailable" }); }      // it landed, but the answer was lost
          if (f) return no({ code: f.code });
          S.writes++; S.docs[path] = text; S.tell(path); setT(ok, 10);
        }, S.lag());
      }); }
    }) };
  }
}
const PATH = "baskets/demo";
function device(server, opt) {
  opt = opt || {};
  const mem = opt.mem || {};
  const g = { localStorage: { getItem: (k) => (k in mem ? mem[k] : null), setItem: (k, v) => { mem[k] = String(v); }, removeItem: (k) => { delete mem[k]; } } };
  if (server) g.claude = { use: () => Promise.resolve(opt.noDb ? null : server.db()) };
  new Function("window", "setTimeout", "clearTimeout", "Date", "Math", src)(g, setT, clearT, FakeDate, FakeMath);
  const B = new g.PMBasket({ project: "demo", id: "demo", rev: opt.rev || 0, applied_batches: opt.applied || [] });
  B.mem = mem; B.connect();
  return B;
}
const stored = (s) => (s.docs[PATH] ? JSON.parse(s.docs[PATH]) : null);
const set = (id, v, was) => ({ op: "task.set", id, status: v, expect: { status: was } });
const shift = (id, days) => ({ op: "task.shift", id, days });
const ops = (B) => B.batch().ops;

(async () => {
  let s = new Server(), a = device(s), b, c, x;
  eq(a.sync.state, "connecting", "says connecting until the database answers");
  await run(200);
  eq([a.sync.state, s.writes], ["saved", 0], "opening an empty page writes nothing");
  a.addOp(set("T-1", "doing", "todo"), "T-1 to Doing"); a.addOp(shift("T-2", 3), "T-2 later");
  eq(a.sync.state, "saving", "shows saving after a change");
  await run(2000);
  eq([a.sync.state, s.writes], ["saved", 1], "two quick changes are one write, without a send button");
  x = stored(s).batch;
  eq([x.format, x.project, x.batch_id, x.ops.length], ["pm-changes/1", "demo", a.state.batch_id, 2], "the document holds a complete pm-changes/1 batch");
  check(!/_label/.test(JSON.stringify(x)), "labels stay out of the batch");

  b = device(s); await run(500);
  eq([ops(b), b.state.ops[0]._label], [ops(a), "T-1 to Doing"], "a second device shows the same basket, with labels");
  b.addOp(shift("T-3", 1), "c"); await run(2000);
  eq(ops(a).length, 3, "the first device gets the change live");
  a.removeAt(0); await run(2000);
  eq([ops(b).map((o) => o.id), ops(a)], [["T-2", "T-3"], ops(b)], "a removal reaches the other device");

  // both change while one is offline
  const memB = Object.assign({}, b.mem);
  c = device(null, { mem: memB }); c.addOp(shift("T-2", 2), "more"); c.addOp({ op: "task.add", title: "New", stage: "Build" }, "n");
  a.addOp(shift("T-2", 10), "x"); a.addOp(shift("T-9", 4), "y"); await run(2000);
  c = device(s, { mem: memB }); await run(2000);
  eq(ops(c).filter((o) => o.op === "task.shift").map((o) => [o.id, o.days]), [["T-2", 15], ["T-3", 1], ["T-9", 4]], "offline changes are merged: 3 + 10 + 2 days, nothing twice");
  check(ops(c).some((o) => o.title === "New"), "the offline new task is kept");

  // cached and failed reads
  s = new Server(); a = device(s); await run(200); a.addOp(shift("T-1", 1), "a"); await run(2000);
  const keep = s.docs[PATH]; s.up = false; s.cached = { exists: false, data: () => undefined, metadata: { fromCache: true, hasPendingWrites: false } };
  b = device(s); b.addOp(shift("T-5", 5), "b"); await run(20000);
  eq([s.docs[PATH] === keep, b.sync.state], [true, "local"], "a cached or missing answer never leads to a write, and the page says only in this browser");
  s.up = true; s.tell(PATH); await run(3000);
  eq([ops(b).map((o) => [o.id, o.days]), b.sync.state], [[["T-1", 1], ["T-5", 5]], "saved"], "once the database answers, both changes are there");

  // no database
  b = device(new Server(), { noDb: true }); b.addOp(shift("T-1", 1), "a"); await run(500);
  eq([b.sync.state, b.count(), JSON.parse(b.mem["pm:demo:basket"]).ops.length], ["local", 1, 1], "without a database the basket works in this browser");
  check(b.prompt().includes('"format": "pm-changes/1"'), "Copy for Cowork still has the JSON");
  // a basket saved by the older page
  s = new Server(); b = device(s, { mem: { "pm:demo:basket": JSON.stringify({ batch_id: "B-old", ops: [shift("T-1", 2)], note: "n", on_conflict: "warn" }) } }); await run(2000);
  eq([stored(s).batch.batch_id, stored(s).batch.note, stored(s).batch.on_conflict], ["B-old", "n", "warn"], "a basket from the older page is carried over");

  // failed writes
  s = new Server(); a = device(s); await run(200); s.failSet = { code: "unavailable" }; a.addOp(shift("T-1", 1), "a"); await run(1000);
  eq(a.sync.state, "local", "a failed write shows as only in this browser");
  s.failSet = null; await run(10000); eq([a.sync.state, stored(s).batch.ops.length], ["saved", 1], "and is retried");
  s.failSet = { code: "invalid_argument" }; const w = s.writes; a.addOp(shift("T-1", 1), "a"); await run(60000);
  eq([a.sync.state, s.writes], ["local", w], "a refused write is not repeated");
  s.failSet = { lose: true }; a.addOp(shift("T-1", 1), "a"); await run(700); s.failSet = null; await run(20000);
  eq([a.sync.state, stored(s).batch.ops], ["saved", [shift("T-1", 3)]], "a write whose answer was lost is not counted twice");

  // applied: nothing changed since
  s = new Server(); a = device(s); await run(200); a.addOp(set("T-1", "doing", "todo"), "a"); a.addOp(shift("T-2", 3), "b"); await run(2000);
  const read1 = stored(s).batch;
  b = device(s, { mem: a.mem, applied: [read1.batch_id] }); await run(2000);
  eq([b.count(), b.swept, stored(s).batch], [0, true, null], "after the batch is applied the basket is empty, in the database too");
  c = device(s, { mem: Object.assign({}, a.mem), applied: [read1.batch_id] }); await run(2000);
  eq([c.count(), stored(s).batch], [0, null], "another device with the old basket does not bring it back");

  // applied: edited after it was read
  s = new Server(); a = device(s); await run(200); a.addOp(set("T-1", "doing", "todo"), "a"); a.addOp(shift("T-2", 3), "b"); a.addOp({ op: "task.add", title: "N", stage: "Build" }, "n"); await run(2000);
  const read2 = stored(s).batch;
  a.addOp(set("T-1", "review", "todo"), "a2"); a.addOp(shift("T-2", 2), "b2"); a.addOp(shift("T-7", 1), "c"); await run(2000);
  const later = stored(s).batch;
  check(later.batch_id !== read2.batch_id && later.contains.includes(read2.batch_id), "editing after a read gives a new batch_id that names the earlier one");
  const fresh = device(s, { applied: [read2.batch_id] }), stale = device(s, { mem: a.mem, applied: [read2.batch_id] }); await run(3000);
  const want = [set("T-1", "review", "doing"), shift("T-2", 2), shift("T-7", 1)];
  eq([ops(fresh), ops(stale), stored(s).batch.ops], [want, want, want], "only the later changes stay, with the new old values");
  check(!(stored(s).batch.contains || []).includes(read2.batch_id), "the rest no longer names the applied batch, so it can be applied");

  // removed after it was read, then applied
  s = new Server(); a = device(s); await run(200); a.addOp(shift("T-2", 3), "T-2 later"); await run(2000);
  const read3 = stored(s).batch.batch_id; a.removeAt(0); await run(2000);
  b = device(s, { mem: a.mem, applied: [read3] }); await run(2000);
  eq(b.count(), 0, "a change taken out of the basket does not come back when an earlier version is applied");
  // moved back by the user after it was read: once applied, the later wish stays in the basket
  s = new Server(); a = device(s); await run(200); a.addOp(set("T-1", "doing", "todo"), "a"); await run(2000);
  const read4 = stored(s).batch.batch_id; a.addOp(set("T-1", "todo", "todo"), "back"); await run(2000);
  eq([a.count(), stored(s).batch], [0, null], "back at the saved value: the basket is empty");
  b = device(s, { mem: a.mem, applied: [read4] }); await run(2000);
  eq(ops(b), [set("T-1", "todo", "doing")], "if the first move was applied anyway, moving back is still pending");
  // Clear, then new changes: the earlier batch has no effect on them
  s = new Server(); a = device(s); await run(200); a.addOp(shift("T-2", 3), "x"); a.batch(); a.clear(); a.addOp(shift("T-4", 1), "y"); await run(2000);
  check(!stored(s).batch.contains && stored(s).batch.ops.length === 1, "Clear starts a new, independent batch");

  // ---------- random runs: two devices, delays, failures and Claude applying what it read ----------
  // For every task: days applied + days still in the basket = all days the user entered. Nothing lost, nothing twice.
  let bad = 0, applies = 0;
  for (let n = 0; n < 400 && bad < 3; n++) {
    let r = n * 7919 + 13 + SEED * 1000003; const rnd = (k) => { r = (r * 1103515245 + 12345) % 2147483648; return Math.floor(r / 65536) % k; };
    s = new Server(); s.lag = () => 5 + rnd(400);
    const applied = [], total = {}, done = {}, mems = [{}, {}]; let D = [device(s, { mem: mems[0] }), device(s, { mem: mems[1] })];
    for (let k = 0; k < 30; k++) {
      const q = rnd(12), i = rnd(2);
      if (q < 7) { const id = "T-" + rnd(3), days = 1 + rnd(5); total[id] = (total[id] || 0) + days; D[i].addOp(shift(id, days), "s"); }
      else if (q === 7) { s.failSet = rnd(2) ? { code: "unavailable" } : { lose: true }; await run(rnd(900)); s.failSet = null; }
      else if (q === 8) { await run(4000); }
      else if (q === 9 && stored(s) && stored(s).batch) {                 // Claude reads, the user goes on, Claude applies, the page is published again
        const t = stored(s).batch;
        if (rnd(2)) { const id = "T-" + rnd(3); total[id] = (total[id] || 0) + 1; D[i].addOp(shift(id, 1), "s"); await run(rnd(1500)); }
        if (!applied.includes(t.batch_id) && !(t.contains || []).some((z) => applied.includes(z))) {
          t.ops.forEach((o) => { done[o.id] = (done[o.id] || 0) + o.days; }); applied.push(t.batch_id); applies++;
        }
        s.subs.forEach((z) => { z.dead = true; }); timers = [];
        D = mems.map((m) => device(s, { mem: m, applied: applied.slice() }));
      }
      await run(rnd(1200));
    }
    await run(60000);
    const left = {}; ((stored(s) || {}).batch || { ops: [] }).ops.forEach((o) => { left[o.id] = (left[o.id] || 0) + o.days; });
    const wrong = Object.keys(total).filter((id) => (done[id] || 0) + (left[id] || 0) !== total[id]);
    const same = JSON.stringify(D[0].state.ops.map((o) => [o.id, o.days]).sort()) === JSON.stringify(D[1].state.ops.map((o) => [o.id, o.days]).sort());
    if (wrong.length || !same || D[0].sync.state !== "saved") { bad++; console.log("  run " + n, JSON.stringify({ total, done, left, same, sync: D.map((d) => d.sync.state) })); }
  }
  check(bad === 0 && applies > 100, "400 random runs (" + applies + " applied batches): no day lost, none counted twice, both devices agree");

  if (fails.length) { console.log(fails.length + " failed"); process.exit(1); }
})().catch((e) => { console.error("exception: " + e.stack); process.exit(2); });
