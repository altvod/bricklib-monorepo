import { testWorkspace } from "./workspace.mjs";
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
  assert.equal(await page.locator("svg.icon-defs symbol").count(),68);
  for(const tab of ["structure","assets","models","operations","settings","overview"]) {
    await page.locator("#"+tab+"-tab").click();
    assert.match(await page.locator("#"+tab+"-tab").getAttribute("class"),/active/);
    if (tab === "assets") {
      await page.locator(".asset-card").filter({hasText: "brick-01-default"}).first().click({timeout: 10000});
      await page.locator(".editor-tab-title").filter({hasText: "brick-01-default"}).first().waitFor({timeout: 10000});
      const gizmo = page.locator(".preview-view-controls:visible").first();
      const mode = gizmo.getByRole("button", {name: "Switch to object rotation"});
      await mode.hover({timeout: 10000});
      assert.equal(await mode.evaluate(b => getComputedStyle(b, "::after").content), '"Switch to object rotation"');
      await mode.click();
      await gizmo.getByRole("button", {name: "Switch to camera rotation"}).click();
    }
  }
  assert.deepEqual(errors, []);
  assert.equal(await page.locator(".error-line:visible").count(),0);
  console.log("Studio loaded and switched all six panels.");
  await page.locator("#structure-tab").click();
  await page.locator(".structure-actions").getByText("Expand all").click();
  const manual = page.locator(".tree-row").filter({hasText: "three-block-line"}).first();
  await manual.scrollIntoViewIfNeeded();
  await manual.click({button: "right"});
  await page.getByText("New manual", {exact: true}).click();
  const dialog = page.getByRole("dialog");
  const id = dialog.locator(".asset-operation-id-input");
  await id.fill("");
  assert.equal(await id.evaluate(input => input === document.activeElement), true);
  await id.fill("draft-guide");
  await dialog.getByText("Ready.", {exact: true}).waitFor();
  await page.keyboard.press("Home");
  await page.keyboard.type("a");
  await dialog.getByText("Ready.", {exact: true}).waitFor();
  assert.equal(await id.inputValue(), "adraft-guide");
  assert.equal(await id.evaluate(input => input === document.activeElement && input.selectionStart === 1), true);
  await dialog.getByRole("button", {name: "Cancel"}).click();
  await testModels(page);
  await testManualEditor(page);
  await testWorkspace(page);
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}

async function testModels(page) {
  await page.locator("#models-tab").click();
  const block = page.locator(".model-card").filter({hasText: "brick-01"}).first();
  await block.locator(".model-thumb img").waitFor();
  await block.getByRole("button", {name: "New geometry from model"}).click();
  const id = page.getByLabel("Geometry ID", {exact:true});
  await id.fill("brick-01");
  assert.equal(await id.evaluate(field => field.validity.valid), false);
  await id.fill("test-model-draft");
  await id.press("Tab");
  await page.locator(".editor-title").filter({hasText:"test-model-draft"}).waitFor();
  await page.locator(".template-bank summary").click();
  if (process.env.STUDIO_REFERENCE_IMAGES) {
    await page.locator(".asset-preview-image:visible").first().waitFor();
    await page.mouse.move(0,0);
    await page.screenshot({path:"docs/public/reference/studio/models.png"});
  }
  const template = page.locator(".template-card").filter({hasText:"block-half-up"});
  await template.dragTo(page.locator(".transformation-step-add-box").first());
  await page.locator(".template-bank[open]").waitFor();
  await page.locator(".model-open").filter({hasText:"brick-02"}).dragTo(page.locator(".model-reference"));
  await page.waitForFunction(() => document.querySelector(".model-reference select")?.value.endsWith("connector.3mf"));
  await page.locator(".preview-toolbar").getByText("Offset", {exact:true}).click();
  await page.locator(".preview-toolbar").getByText("Original", {exact:true}).waitFor();
  await page.locator(".editor-preview-pane .asset-preview-image").first().waitFor();
  await page.locator(".primary-editor-tab").filter({hasText:"Source"}).click();
  const source = await page.locator("textarea:visible").first().inputValue();
  assert.match(source, /block_size/);
  assert.match(source, /bricks\/connector.3mf/);
  assert.match(source, /test-model-draft/);
  page.once("dialog", dialog => dialog.accept());
  await page.locator(".editor-tab.active .editor-tab-close").click();
  await page.locator("#assets-tab").click();
  console.log("Checked model drafts, ID conflicts, template drops and model reassignment.");
}
