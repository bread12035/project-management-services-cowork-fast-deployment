/* ui_req_steps.js: the Requirement Clarification page without and with a requirement (called by run_all.py; skipped when jsdom is missing).
 * Usage: node ui_req_steps.js <view.html; project-a has no requirement, project-b has R-1 with Step 1 done and Step 2 in progress>
 * jsdom has no layout, so this checks behaviour and text, not how the page looks. */
const { JSDOM, VirtualConsole } = require("jsdom");
const html = require("fs").readFileSync(process.argv[2], "utf8");
const fails = [], errs = [];
const check = (c, msg) => { if (!c) fails.push(msg); console.log((c ? "  ok " : "  x ") + msg); };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const TITLES = ["Requirement Input", "Grill-me", "Acceptance Criteria", "Spec", "Doc Review", "Final Spec", "Architecture + Feature Map", "Job Cards + Timeline"];

async function open(project, hash) {
  const vc = new VirtualConsole(); vc.on("jsdomError", (e) => { if (!/Not implemented/.test(e.message)) errs.push(e.message); });
  const w = new JSDOM(html, { url: "https://page.test/" + hash, runScripts: "dangerously", pretendToBeVisual: true, virtualConsole: vc, beforeParse(w) {
    w.innerWidth = 1360; w.scrollTo = () => {}; w.addEventListener("error", (e) => errs.push(e.message)); w.localStorage.setItem("pm:current", project);
  } }).window;
  await wait(60);
  const d = w.document, all = (q) => [...d.querySelectorAll(q)], text = (q) => (d.querySelector(q) || { textContent: "" }).textContent;
  return { w, d, all, text, titles: () => all("#center .fbox h2").map((e) => e.textContent.replace(/^\d/, "")), nums: () => all("#center .fbox h2 .num").map((e) => e.textContent).join("") };
}

(async () => {
  const a = await open("project-a", "#req");
  check(a.all("#center .fstep .fs-n").length === 8 && a.all("#center .fs-n.fs-todo").length === 8, "no requirement: the stepper shows 8 steps, none started");
  check(a.nums() === "12345678" && JSON.stringify(a.titles()) === JSON.stringify(TITLES), "no requirement: the boxes list Step 1 to Step 8 in order");
  check(a.all("#center .fbox.fb-todo").length === 8 && a.all("#center .fbox").every((e) => e.textContent.includes("Not done yet")), "no requirement: every box says Not done yet");
  check(a.text(".fs-h").includes("No requirement yet") && a.text(".fs-h").includes("0 / 8 done"), "no requirement: the header says so and counts 0 / 8");
  check(a.text("#fbox-1").includes("New requirement: <title>") && a.text("#right").includes("New requirement: <title>"), "no requirement: Step 1 says how to add one");
  check(!/undefined|null|NaN/.test(a.text("#center") + a.text("#right")), "no requirement: no empty values in the text");
  a.d.querySelector('.fstep a[aria-label^="Step 7"]').click(); await wait(20);
  check(a.text("#right").includes("Step 7 · Architecture + Feature Map") && a.d.querySelector("#fbox-7.sel"), "no requirement: clicking a step opens its explanation");
  for (const pg of ["features", "main", "timeline", "arch", "report"]) check((await open("project-a", "#" + pg)).all(".fstep").length === 0, "no requirement: page " + pg + " has no stepper");

  const b = await open("project-b", "#req");
  const st = b.all("#center .fs-n").map((e) => e.className.match(/fs-(done|doing|todo|stale)/)[1]).join(" ");
  check(st === "done doing todo todo todo todo todo todo", "with a requirement: the stepper shows its real progress");
  check(b.text(".fs-h").includes("R-1") && b.text(".fs-h").includes("Sample requirement") && b.text(".fs-h").includes("1 / 8 done"), "with a requirement: its id, title and count show");
  check(b.nums() === "12345678" && b.text("#fbox-1").includes("the requirement text") && !b.text("#center").includes("New requirement:"), "with a requirement: the boxes show its content");
  check((await open("project-b", "#main")).all(".fstep .fs-n").length === 8, "with a requirement: the other pages keep the stepper");
  check(errs.length === 0, "no JS errors" + (errs.length ? ": " + errs.join(" | ") : ""));
  if (fails.length) { console.log(fails.length + " failed"); process.exit(1); }
  process.exit(0);
})().catch((e) => { console.error("exception: " + e.stack); process.exit(2); });
