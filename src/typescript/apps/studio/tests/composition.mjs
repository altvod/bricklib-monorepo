import assert from "node:assert/strict";

// Inspect the bundled composition without changing any source files.
export async function testComposition(page) {
  await page.locator("#structure-tab").click();
  await page.locator(".structure-actions").getByText("Expand all").click();
  await page.locator(".tree-row").filter({ hasText: "assembled-line" }).first().click();
  const editor = page.locator(".composition-editor");
  const click = (name) => editor.getByRole("button", { name, exact: true }).click();
  const image = editor.locator("img");
  await image.waitFor();
  const original = await image.getAttribute("src");
  await click("right");
  await image.waitFor();
  assert.notEqual(await image.getAttribute("src"), original);
  await click("Zoom in");
  await click("Capture current view");
  await editor.getByLabel("Width (mm)", { exact: true }).waitFor();
  await click("Duplicate");
  await editor.getByText("view-1", { exact: true }).waitFor();
  await editor.getByLabel("Floor position").selectOption("fixed");
  await editor.getByLabel("Floor Z (mm)").waitFor();
  await click("Add brick");
  await editor.getByText("Instances · 8").waitFor();
  await page.locator(".primary-editor-tab").filter({ hasText: "Source" }).click();
  const source = await page.locator(".source-editor").inputValue();
  assert.match(source, /type: fixed/);
  assert.match(source, /floor_position: fixed/);
  assert.match(source, /floor_z_mm: 0/);
  assert.match(source, /id: view-1/);
  await page.locator(".editor-actions").getByRole("button", { name: "Revert" }).click();
  await page.locator(".staged-action-modal").getByRole("button", { name: "Revert" }).click();
  await page.locator(".editor-tab.active .editor-tab-close").click();
}
