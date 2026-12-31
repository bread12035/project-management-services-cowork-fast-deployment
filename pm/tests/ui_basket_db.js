/* ui_basket_db.js: the built page with a fake artifact database (called by run_all.py; skipped when jsdom is missing).
 * Usage: node ui_basket_db.js <view.html with project-a and project-b>
 * jsdom has no layout, so this checks behaviour and text, not how the page looks. */
const { JSDOM, VirtualConsole } = require("jsdom");
const fs = require("fs");
const html = fs.readFileSync(process.argv[2], "utf8");
const fails = [], errs = [];
const check = (c, msg) => { if (!c) fails.push(msg); console.log((c ? "  ok " : "  x ") + msg); };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

const docs = {}, subs = [];
const snap = (p) => ({ exists: p in docs, data: () => (p in docs ? JSON.parse(docs[p]) : undefined), metadata: { fromCache: false, hasPendingWrites: false } });
const tell = (p) => subs.filter((s) => s.p === p).forEach((s) => setTimeout(() => s.f(snap(p)), 5));
const db = { doc: (p) => ({ onSnapshot: (f) => { subs.push({ p, f }); setTimeout(() => f(snap(p)), 5); return () => {}; }, set: async (b) => { await wait(5); docs[p] = JSON.stringify(b); tell(p); } }) };

function open(opt) {
  opt = opt || {};
  const vc = new VirtualConsole(); vc.on("jsdomError", (e) => { if (!/Not implemented/.test(e.message)) errs.push(e.message); });
  const dom = new JSDOM(opt.html || html, { url: "https://page.test/#main", runScripts: "dangerously", pretendToBeVisual: true, virtualConsole: vc, beforeParse(w) {
    w.scrollTo = () => {}; w.addEventListener("error", (e) => errs.push(e.message));
    if (opt.db !== false) w.claude = { use: async (n) => (n === "db" ? db : null) };
    for (const k in opt.mem || {}) w.localStorage.setItem(k, opt.mem[k]);
  } });
  const w = dom.window, d = w.document;
  const $ = (q) => d.querySelector(q), fire = (el, t) => { const e = new w.Event(t, { bubbles: true, cancelable: true }); el.dispatchEvent(e); };
  return { w, d, $, fire, short: () => ($("#top [data-sync]") || {}).textContent, long: () => ($("#drawer [data-sync]") || {}).textContent,
    move: (id, col) => { fire($('.kcard[data-card="' + id + '"]'), "dragstart"); fire($('.bcol[data-col="' + col + '"]'), "drop"); fire(d, "dragend"); },
    col: (id) => $('.kcard[data-card="' + id + '"]').closest("[data-col]").getAttribute("data-col"),
    click: (q) => $(q).click(), badge: () => ($("#top .badge") || {}).textContent,
    mem: () => Object.fromEntries(Object.keys(w.localStorage).map((k) => [k, w.localStorage.getItem(k)])) };
}
const stored = (id) => (docs["baskets/" + id] ? JSON.parse(docs["baskets/" + id]) : null);

(async () => {
  const a = open(); await wait(80);
  check(!a.short() && Object.keys(docs).length === 0, "opening the page writes nothing and shows no label for an empty basket");
  const was = a.col("T-104");
  a.move("T-104", "review"); 
  check(a.short() === "Saving", "a moved card shows Saving");
  await wait(800);
  const s1 = stored("project-a");
  check(a.short() === "Saved to database" && s1.batch.format === "pm-changes/1" && s1.batch.project === "project-a" && s1.batch.ops[0].id === "T-104" && s1.batch.ops[0].status === "review", "the move is in the database without a send button");
  a.click('#top [data-act="drawer"]');
  check(/Saved to the database at \d\d:\d\d/.test(a.long()) && a.$("#drawer").textContent.includes("Copy for Cowork") && a.$("#bout").value.includes(s1.batch.batch_id), "the drawer says it is saved, still has Copy for Cowork, and shows the same batch");

  const b = open(); await wait(80);
  check(b.col("T-104") === "review" && b.badge() === "1", "a second device opens with the same basket");
  a.$("#bnote").focus(); a.$("#bnote").value = "half typed";
  b.move("T-104", was); await wait(800);
  check(stored("project-a").batch === null, "moving the card back empties the stored basket");
  check(a.$("#bnote") && a.$("#bnote").value === "half typed", "a field being typed in is not rebuilt when the other device changes something");
  a.$("#bnote").blur(); await wait(30);
  check(a.col("T-104") === was && !a.badge(), "it catches up when the field is left");

  // projects are kept apart
  a.move("T-104", "review"); const sel = a.$("#pm-project"); sel.value = "project-b"; a.fire(sel, "change"); await wait(800);
  check(stored("project-a").batch.ops.length === 1 && !stored("project-b") && !a.badge(), "switching project right after a change still saves it, and only there");
  a.move("T-106", "doing"); await wait(800);
  check(stored("project-b").batch.project === "project-b" && stored("project-b").batch.ops[0].id === "T-106", "each project has its own document");

  // the page is published again after the batch was applied
  const id = stored("project-a").batch.batch_id;
  const mem = a.mem(); mem["pm:current"] = "project-a";
  const next = html.replace(/(<script id="pm-data"[^>]*>)([\s\S]*?)(<\/script>)/, (m, x, y, z) => { const j = JSON.parse(y); j.projects["project-a"].applied_batches = [id]; return x + JSON.stringify(j).replace(/<\//g, "<\\/") + z; });
  const c = open({ html: next, mem }); await wait(300);
  check(!c.badge() && stored("project-a").batch === null, "after the batch is applied, the page empties the basket and the database copy");
  c.click('#top [data-act="drawer"]');
  check(c.$("#drawer").textContent.includes("already applied"), "and says why");

  // no database (Cowork, a file on disk)
  const n = Object.keys(docs).length, e = open({ db: false }); await wait(50);
  e.move("T-104", "review"); e.click('#top [data-act="drawer"]'); await wait(700);
  check(e.short() === "Only in this browser" && /use Copy for Cowork/.test(e.long()) && e.$("#bout").value.includes("pm-changes/1") && Object.keys(docs).length === n, "without a database the page works and says the basket is only in this browser");

  check(errs.length === 0, "no script errors" + (errs.length ? ": " + errs.join(" | ") : ""));
  if (fails.length) { console.log(fails.length + " failed"); process.exit(1); }
  process.exit(0);
})().catch((e) => { console.error("exception: " + e.stack); process.exit(2); });
