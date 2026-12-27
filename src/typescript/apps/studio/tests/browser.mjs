import { checkPreviewFrame } from "./preview-frames.mjs";
import { testStudioConfig } from "./studio-config.mjs";
import { testPortArrows } from "./port-arrows.mjs";
import { testBrickProfile } from "./brick-profile.mjs";
import { testExternalApps } from "./external-apps.mjs";
import { testStashes, testStashOperations } from "./stashes.mjs";
import { testArrangements } from "./arrangements.mjs";
import { checkViewControls } from "./view-controls.mjs";
import { testLightShadows } from "./light-shadows.mjs";
import { testComposition } from "./composition.mjs";
import { testStructuredEdits } from "./structured-edits.mjs";
import { testAssetFilters } from "./asset-filters.mjs";
import { testMaterialSpecks } from "./material-specks.mjs";
import { testWorkspace } from "./workspace.mjs";
import { testManualEditor, testSetQuantities } from "./manual-editor.mjs";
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
  assert.equal(await page.locator("svg.icon-defs symbol").count(),73);
  const configPage = await browser.newPage();
  configPage.on("pageerror", e => errors.push(e.message));
  await configPage.goto(page.url(), {waitUntil:"networkidle"});
  await testStudioConfig(configPage);
  await configPage.close();
  await testExternalApps(browser, page.url());
  const profilePage = await browser.newPage();
  profilePage.on("pageerror", e => errors.push(e.message));
  await profilePage.goto(page.url(), {waitUntil: "networkidle"});
  await testPortArrows(profilePage);
  await testBrickProfile(profilePage);
  await profilePage.close();
  await testStashes(page);
  await testStashOperations(browser,page.url());
  await testComposition(page);
  await testStructuredEdits(page);
  await testAssetFilters(page);
  for(const tab of ["structure","assets","stashes","models","operations","settings","overview"]) {
    await page.locator("#"+tab+"-tab").click();
    assert.match(await page.locator("#"+tab+"-tab").getAttribute("class"),/active/);
    if (tab === "assets") {
      await page.locator(".asset-card").filter({hasText: "brick-01-default"}).first().click({timeout: 10000});
      await page.locator(".editor-tab-title").filter({hasText: "brick-01-default"}).first().waitFor({timeout: 10000});
      await checkPreviewFrame(page.locator(".connection-asset-preview-image").first(), true);
      await checkPreviewFrame(page.locator(".editor-preview .asset-preview-image").first(), true);
      const gizmo = page.locator(".preview-view-controls:visible").first();
      await checkViewControls(gizmo);
      const mode = gizmo.getByRole("button", {name: "Switch to object rotation"});
      await mode.hover({timeout: 10000});
      assert.equal(await mode.evaluate(b => getComputedStyle(b, "::after").content), '"Switch to object rotation"');
      await mode.click();
      await gizmo.getByRole("button", {name: "Switch to camera rotation"}).click();
    }
  }
  assert.deepEqual(errors, []);
  assert.equal(await page.locator(".error-line:visible").count(),0);
  console.log("Studio loaded and switched all seven panels.");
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
  await testMaterializations(page);
  await testManualEditor(page);
  await testWorkspace(page);
  await testMaterialSpecks(page);
  await testLightShadows(page);
  await testSetQuantities(page);
  await testArrangements(page);
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}

async function testModels(page) {
  await page.locator("#models-tab").click();
  const block = page.locator(".model-card").filter({hasText: "brick-01"}).first();
  await checkPreviewFrame(block.locator(".model-thumb img"), true);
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
  await page.getByRole("button", {name:"Materializations",exact:true}).click();
  await page.getByText("Save this geometry before creating materialized bricks.").waitFor();
  assert.equal(await page.locator(".materialization-add").count(),0);
  page.once("dialog", dialog => dialog.accept());
  await page.locator(".editor-tab.active .editor-tab-close").click();
  await page.locator("#assets-tab").click();
  console.log("Checked model drafts, ID conflicts, template drops and model reassignment.");
}

async function testMaterializations(page) {
  await page.locator("#models-tab").click();
  await page.locator(".model-open").filter({hasText:"brick-03"}).click();
  await page.getByRole("button", {name:"Materializations",exact:true}).click();
  const multi = page.locator(".materialization-card").filter({hasText:"brick-03-two-color"});
  await checkPreviewFrame(multi.locator(".asset-preview-image"), true);
  assert.equal(await multi.locator(".materialization-swatch").count(),2);
  assert.equal(await page.locator(".preview-toolbar").count(),0);
  await page.locator(".editor-tab.active .editor-tab-close").click();
  await page.locator(".model-open").filter({hasText:"brick-02"}).click();
  await page.getByRole("button", {name:"Materializations",exact:true}).click();
  await page.getByRole("button",{name:"Find materials in Assets"}).click();
  const existing = page.locator(".materialization-card").filter({hasText:"brick-02-default"});
  await page.locator('.asset-card[aria-label^="example-material,"]').dragTo(existing);
  const dialog = page.getByRole("dialog",{name:"New materialized brick"});
  await dialog.getByText("Ready.",{exact:true}).waitFor();
  await dialog.getByText("This material is already used by brick-02-default.").waitFor();
  const id = dialog.getByLabel("ID",{exact:true});
  assert.equal(await id.inputValue(),"brick-02-example-material");
  assert.equal(await dialog.getByLabel("Open in a new tab").isChecked(),false);
  await dialog.getByRole("combobox",{name:"Material",exact:true}).selectOption({label:"example-accent-material · example"});
  await dialog.getByText("Ready.",{exact:true}).waitFor();
  assert.equal(await id.inputValue(),"brick-02-example-accent-material");
  await id.fill("custom-brick");
  await dialog.getByRole("combobox",{name:"Material",exact:true}).selectOption({label:"example-material · example"});
  await dialog.getByText("Ready.",{exact:true}).waitFor();
  assert.equal(await id.inputValue(),"custom-brick");
  await page.keyboard.press("Escape");
  await page.getByRole("button",{name:"Add materialized brick"}).click();
  await dialog.getByRole("button",{name:"Cancel"}).click();
  await Promise.all([
    page.waitForResponse(response => response.url().endsWith("/api/libraries/models")),
    page.getByRole("button",{name:"Refresh materializations"}).click(),
  ]);
  assert.equal(await page.locator("#asset-type-filter").inputValue(),"material");
  await page.locator(".editor-tab.active .editor-tab-close").click();
  await page.locator("#asset-type-filter").selectOption("");
  console.log("Checked materialization cards, drop, ID suggestions, duplicate warning and cancel.");
}
