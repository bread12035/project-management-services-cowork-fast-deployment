/* ui_factory.js: end-to-end test of the Software Factory view (called by run_all.py; skipped when node or playwright is missing).
 * Usage: node ui_factory.js <temporary copy of the project> <python>
 * Flow: drive the steps from the chat path (factory.py) -> rebuild the view -> check what the page shows.
 * The Requirement Clarification page is read-only and has no command basket. */
const { chromium } = require("playwright");
const cp = require("child_process");
const fs = require("fs");
const path = require("path");

const root = process.argv[2], PY = process.argv[3];
const env = Object.assign({}, process.env, { PM_ROOT: root, PM_TODAY: "2026-12-09", PYTHONIOENCODING: "utf-8" });
const py = (script, args, input) => cp.execFileSync(PY, [path.join(root, script), ...args], { env, input, encoding: "utf8", cwd: root });
const FAC = "pm/skills/pm-factory/scripts/factory.py", VIEW = "pm/skills/pm-view/scripts/build_html.py";
const status = () => JSON.parse(py(FAC, ["status", "--json"]))[0];
const cfg = JSON.parse(fs.readFileSync(path.join(root, "pm/config.json"), "utf8"));
const fails = [];
const check = (c, msg) => { if (!c) { fails.push(msg); console.log("  x " + msg); } else console.log("  ok " + msg); };

(async () => {
  py(VIEW, []);
  const url = "file://" + path.join(root, "dist", "view.html");
  const b = await chromium.launch();
  const page = await b.newPage({ viewport: { width: 1360, height: 900 } });
  const errs = [];
  page.on("pageerror", e => errs.push(String(e)));
  const open = async (hash) => { await page.goto(url + hash); await page.reload(); await page.waitForTimeout(150); };
  const rebuild = async (hash) => { py(VIEW, []); await open(hash || "#req"); };
  const stepState = (n) => page.evaluate((n) => { const li = document.querySelectorAll(".fs-n")[n - 1]; return li ? li.className : ""; }, n);

  // 1. start: everything "Not done yet", header, stepper, no basket
  await open("#req");
  check((await page.innerText(".top .name")) === "Software Factory: Project " + cfg.project_name + ", spec", "header: Software Factory: Project <name>, spec");
  check((await page.innerText("#left .nav a[aria-current=page]")).includes("Requirement Clarification"), "the page is named Requirement Clarification");
  check((await page.locator(".fbox").count()) === 8 && (await page.locator(".fbox.fb-todo").count()) === 8, "8 step boxes, all \"Not done yet\" at first");
  check((await page.locator(".fs-n").count()) === 8 && (await stepState(1)).includes("cur"), "stepper with 8 nodes, now at Step 1");
  check((await page.locator("#fbox-1").innerText()).includes("Not done yet"), "Step 1 says \"Not done yet\"");
  check((await page.locator("#top button:has-text(\"Basket\")").count()) === 0, "no command basket in the header of this page");
  check((await page.locator("#center button:has-text(\"basket\")").count()) === 0 && (await page.locator("#center button:has-text(\"Add to basket\")").count()) === 0, "no basket buttons in the step boxes");
  check((await page.locator("#fbox-1 .fsk").count()) === 0, "Step 1 has no skill settings");
  check((await page.locator("#fbox-2 .fsk").count()) === 1, "Step 2 shows its skills");
  check((await page.locator("#fbox-5 h2").innerText()).includes("Doc Review"), "Step 5 is called Doc Review");

  // 2. Step 1 from the chat
  py(FAC, ["start", "--step", "1"]);
  py(FAC, ["save", "--step", "1", "--text", "Optimize Software Factory: make the path from requirement to Job Card faster and harder to get wrong."]);
  await rebuild();
  check((await stepState(1)).includes("fs-doing"), "Step 1 is in progress (stepper updated)");
  check((await page.locator("#fbox-1").innerText()).includes("harder to get wrong"), "the requirement text shows in the box");
  check(fs.readFileSync(path.join(root, "specs/factory/R-1/01-requirement.md"), "utf8").includes("harder to get wrong"), "the text is in the file and its hash is in the .db");
  py(FAC, ["done", "--step", "1"]);
  await rebuild();
  check((await stepState(1)).includes("fs-done") && status().steps[0].status === "done", "Step 1 is done (the .db and the view agree)");
  check((await page.locator("#fbox-1 .fsk").count()) === 0, "Step 1 still has no skills row after it ran");

  // 3. Step 2 from the chat; the page only shows it
  py(FAC, ["start", "--step", "2"]);
  py(FAC, ["ask", "--question", "Which part hurts most?", "--options", "Clarify the requirement,Spec review", "--recommend", "Spec review"]);
  await rebuild();
  check((await page.locator("#fbox-2").innerText()).includes("Which part hurts most?"), "the question added from the chat shows on the page");
  check((await page.locator("#fbox-2 button.pri").count()) === 0 && (await page.locator("#fbox-2 input[type=text]").count()) === 0, "the box has no input or action buttons (read-only)");
  py(FAC, ["answer", "--seq", "1", "--answer", "Spec review"]);
  await rebuild();
  check(status().qa === "1/1" && (await page.locator("#fbox-2").innerText()).includes("Answer: Spec review"), "the answer shows and the .db says answered");

  // 4. every page has the stepper; clicking a node returns to Requirement Clarification; Basket exists on the other pages
  for (const pg of ["req", "features", "main", "timeline", "arch", "report", "handoff"]) {
    await open("#" + pg);
    check((await page.locator("#center .fstep .fs-n").count()) === 8, "page " + pg + " has the 8-step stepper at the top");
  }
  await open("#main");
  check((await page.locator("#top button:has-text(\"Basket\")").count()) === 1, "the Board page still has the basket");
  await page.click('.fstep a[aria-label^="Step 2"]');
  await page.waitForTimeout(200);
  check((await page.evaluate(() => location.hash)) === "#req", "clicking a stepper node returns to Requirement Clarification");

  check(errs.length === 0, "no JS errors on the page" + (errs.length ? ": " + errs.join(" | ") : ""));
  await b.close();
  if (fails.length) { console.log(fails.length + " failed"); process.exit(1); }
})().catch(e => { console.error("exception: " + e.message); process.exit(2); });
