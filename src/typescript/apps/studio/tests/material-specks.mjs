import assert from "node:assert/strict";

// Exercise the structured editor on an unsaved example material.
export async function testMaterialSpecks(page) {
  await page.locator("#assets-tab").click();
  await page.locator("#asset-type-filter").selectOption("material");
  await page.locator(".asset-card").filter({hasText: "example-accent-material"}).click();
  const finish = page.getByRole("combobox", {name: "Finish"});
  await finish.waitFor();
  assert.equal(await finish.inputValue(), "grain");
  const grain = page.getByLabel("Grain size (mm)", {exact: true});
  assert.equal(await grain.inputValue(), "0.15");
  await grain.fill("0.24");
  await page.getByLabel("Normal strength", {exact: true}).fill("0");
  await finish.selectOption("smooth");
  await grain.waitFor({state: "detached"});
  await finish.selectOption("grain");
  assert.equal(await grain.inputValue(), "0.24");
  const add = page.getByRole("button", {name: "Add speck"});
  const texture = () => page.locator(".material-preview-summary .material-swatch-fill")
    .evaluate(element => element.style.backgroundImage);
  assert.equal(await texture(), "");
  const rows = page.locator(".material-speck-row");
  await add.click();
  await rows.first().waitFor();
  await add.click();
  await rows.nth(1).waitFor();
  await rows.first().getByLabel("Color").fill("#221133");
  const size = rows.first().getByLabel("Size (mm)");
  await size.fill("0.4");
  await size.blur();
  const coverage = rows.last().getByLabel("Coverage (%)");
  await coverage.fill("8");
  await coverage.blur();
  await page.getByText("Specks 13%", {exact: true}).waitFor();
  assert.match(await texture(), /^url\("data:image\/png/);
  const source = page.locator(".primary-editor-tab", {hasText: "Source"});
  await source.click();
  await page.waitForFunction(() => document.querySelector(".source-editor")?.value.includes("coverage: 0.08"));
  const text = await page.locator(".source-editor").inputValue();
  assert.match(text, /#221133/);
  assert.match(text, /size: 0.4/);
  assert.match(text, /scale_mm: 0.24/);
  assert.match(text, /normal_strength: 0(?:\.0)?\s/);
  await page.locator(".primary-editor-tab", {hasText: "Editor"}).click();
  await rows.last().getByRole("button", {name: "Remove speck"}).click();
  await rows.nth(1).waitFor({state: "detached"});
  await rows.first().getByRole("button", {name: "Remove speck"}).click();
  await rows.first().waitFor({state: "detached"});
  assert.equal(await texture(), "");
  await source.click();
  assert.doesNotMatch(await page.locator(".source-editor").inputValue(), /specks:/);
}
