/* ui_factory.js：Coding Factory 畫面端到端測試（由 run_all.py 呼叫；沒有 node 或 playwright 時會被略過）。
 * 用法：node ui_factory.js <專案暫存副本> <python>
 * 流程：畫面按鈕 → 指令籃 → 「複製給 Cowork」（攔截 clipboard）→ crud.py apply-batch → 重建畫面 → 檢查。 */
const { chromium } = require("playwright");
const cp = require("child_process");
const fs = require("fs");
const path = require("path");

const root = process.argv[2], PY = process.argv[3];
const env = Object.assign({}, process.env, { PM_ROOT: root, PM_TODAY: "2026-12-09", PYTHONIOENCODING: "utf-8" });
const py = (script, args, input) => cp.execFileSync(PY, [path.join(root, script), ...args], { env, input, encoding: "utf8", cwd: root });
const FAC = "pm/skills/pm-factory/scripts/factory.py", CRUD = "pm/skills/pm-crud/scripts/crud.py", VIEW = "pm/skills/pm-view/scripts/build_view.py";
const status = () => JSON.parse(py(FAC, ["status", "--json"]))[0];
const fails = [];
const check = (c, msg) => { if (!c) { fails.push(msg); console.log("  ✗ " + msg); } else console.log("  ✓ " + msg); };

(async () => {
  py(VIEW, []);
  const url = "file://" + path.join(root, "dist", "view.html");
  const b = await chromium.launch();
  const page = await b.newPage({ viewport: { width: 1360, height: 900 } });
  const errs = [];
  page.on("pageerror", e => errs.push(String(e)));
  await page.addInitScript(() => { Object.defineProperty(navigator, "clipboard", { value: { writeText: async t => { window.__copied = t; } }, configurable: true }); });
  const open = async (hash) => { await page.goto(url + hash); await page.reload(); await page.waitForTimeout(150); };
  const apply = async () => {                       // 指令籃 → 複製給 Cowork → apply-batch → 重建
    await page.click('button:has-text("指令籃")');
    await page.click('button:has-text("複製給 Cowork")');
    const text = await page.evaluate(() => window.__copied);
    const m = /```json\n([\s\S]*?)\n```/.exec(text || "");
    if (!m) throw new Error("複製的內容裡沒有 JSON：" + text);
    const res = JSON.parse(py(CRUD, ["apply-batch"], m[1]));
    if (res.status !== "applied") throw new Error("套用失敗：" + JSON.stringify(res).slice(0, 400));
    py(VIEW, []);
    await open("#req");
    return res;
  };
  const stepState = (n) => page.evaluate((n) => { const li = document.querySelectorAll(".fs-n")[n - 1]; return li ? li.className : ""; }, n);

  // 1. 初始：全部「尚未完成」、header、進度圖
  await open("#req");
  check((await page.innerText(".top .name")) === "Coding Factory: Project 實作優化, spec", "header：Coding Factory: Project 實作優化, spec");
  check((await page.innerText("#left .nav a[aria-current=page]")).includes("Requirement Clarification"), "導覽名稱是 Requirement Clarification");
  check((await page.locator(".fbox").count()) === 8 && (await page.locator(".fbox.fb-todo").count()) === 8, "8 個步驟方塊，一開始都是「尚未完成」");
  check((await page.locator(".fs-n").count()) === 8 && (await stepState(1)).includes("cur"), "進度圖 8 個節點，目前在 Step 1");
  check((await page.locator("#fbox-1").innerText()).includes("尚未完成"), "Step 1 顯示「尚未完成」");
  check(await page.locator('button:has-text("放進指令籃：開始 Step 2")').isDisabled(), "Step 2 要等 Step 1 完成才能開始");

  // 2. 路徑 ①：畫面 → 指令籃 → 貼到聊天室（apply-batch）
  await page.click('button:has-text("放進指令籃：開始 Step 1")');
  check((await page.innerText(".badge")) === "1", "按下開始之後指令籃有 1 個操作");
  await apply();
  check((await stepState(1)).includes("fs-doing"), "套用後 Step 1 進行中（進度圖更新）");
  await page.fill("#fbox-1 textarea", "優化 Coding Factory：讓需求到 Job Card 的流程更快、更不容易漏。");
  await page.click('button:has-text("存入 Step 1 文件")');
  await apply();
  check(fs.readFileSync(path.join(root, "specs/factory/R-1/01-requirement.md"), "utf8").includes("更不容易漏"), "需求文字寫進檔案，hash 記進 .db");
  await page.click('button:has-text("完成 Step 1")');
  await apply();
  check((await stepState(1)).includes("fs-done") && status().steps[0].status === "done", "Step 1 完成（.db 與畫面一致）");

  // 3. Step 2：路徑 ②（直接在聊天室改 = CLI）＋ 路徑 ①（畫面回答）
  await page.click('button:has-text("放進指令籃：開始 Step 2")');
  await apply();
  py(FAC, ["ask", "--question", "最痛的環節是哪一段？", "--options", "需求釐清,Spec 審查", "--recommend", "Spec 審查"]);
  py(VIEW, []); await open("#req");
  check((await page.locator("#fbox-2").innerText()).includes("最痛的環節是哪一段？"), "聊天室新增的問題出現在畫面");
  await page.click('#fbox-2 button:has-text("Spec 審查")');
  await page.click('#fbox-2 button:has-text("送出答案")');
  await apply();
  check(status().qa === "1/1", "畫面回答 → .db 記成已回答");

  // 4. 技能設定
  await page.click('#fbox-2 button:has-text("技能設定")');
  await page.uncheck('#fbox-2 input[type=checkbox] >> nth=0');   // grill-me 取消
  await page.check('#fbox-2 .fsklist label:has-text("ryan-coding-skills") input');
  await page.click('#fbox-2 button:has-text("套用技能設定")');
  await apply();
  check(JSON.stringify(status().steps[1].skills) === JSON.stringify(["ryan-coding-skills"]), "技能設定寫進 .db");

  // 5. 每一頁上方都有進度圖，點進度圖回到 Requirement Clarification
  for (const pg of ["main", "timeline", "dag", "sdd", "req", "arch", "dreaming", "handoff", "report"]) {
    await open("#" + pg);
    check((await page.locator("#center .fstep .fs-n").count()) === 8, "頁面 " + pg + " 上方有 8 步進度圖");
  }
  await open("#main");
  await page.click('.fstep a[aria-label^="Step 2"]');
  await page.waitForTimeout(200);
  check((await page.evaluate(() => location.hash)) === "#req", "點進度圖的節點會回到 Requirement Clarification");

  check(errs.length === 0, "頁面沒有 JS 錯誤" + (errs.length ? "：" + errs.join(" | ") : ""));
  await b.close();
  if (fails.length) { console.log("失敗 " + fails.length + " 項"); process.exit(1); }
})().catch(e => { console.error("例外：" + e.message); process.exit(2); });
