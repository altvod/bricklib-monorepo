import { testManualEditor } from "./manual-editor.mjs";
import assert from "node:assert/strict";
import { chromium } from "playwright-core";

const browser = await chromium.launch({channel: "chrome", headless: true});
try {
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("console", m => { if (m.type() === "error") console.error(m.text()); });
  await page.goto(process.env.STUDIO_URL || "http://127.0.0.1:8764/", {waitUntil:"networkidle"});
  assert.deepEqual(errors, []);
  assert.equal(await page.locator("svg.icon-defs symbol").count(),65);
  for(const tab of ["structure","assets","operations","settings","overview"]) {
    await page.locator("#"+tab+"-tab").click();
    assert.match(await page.locator("#"+tab+"-tab").getAttribute("class"),/active/);
    if (tab === "assets") {
      await page.locator(".asset-card").filter({hasText: "brick-01-default"}).first().click({timeout: 10000});
      await page.locator(".editor-tab-title").filter({hasText: "brick-01-default"}).first().waitFor({timeout: 10000});
    }
  }
  assert.deepEqual(errors, []);
  assert.equal(await page.locator(".error-line:visible").count(),0);
  console.log("Studio loaded and switched all five panels.");
  await testManualEditor(page);
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
