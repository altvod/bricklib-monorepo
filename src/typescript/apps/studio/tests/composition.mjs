import { checkPreviewFrame } from "./preview-frames.mjs";
import { checkViewControls } from "./view-controls.mjs";
import assert from "node:assert/strict";

// Inspect the bundled composition without changing any source files.
export async function testComposition(page) {
  await page.locator("#structure-tab").click();
  await page.locator(".structure-actions").getByText("Expand all").click();
  await page.locator(".tree-row").filter({ hasText: "assembled-line" }).first().click();
  const editor = page.locator(".composition-editor");
  const click = (name) => editor.getByRole("button", { name, exact: true }).click();
  const preview = page.locator(".composition-preview");
  const image = preview.locator(".composition-stage img");
  await image.waitFor();
  const strip = preview.locator(".composition-filmstrip");
  await strip.locator("img[src]").nth(3).waitFor();
  await checkPreviewFrame(image, true);
  for (const thumb of await strip.locator("img[src]").all()) await checkPreviewFrame(thumb);
  await checkViewControls(preview.locator(".preview-view-controls"));
  await checkViewControls(preview.locator(".preview-view-corner"));
  const openMenu = () => preview.getByRole("button", {name: "Render", exact: true}).click();
  await openMenu();
  const renderer = preview.getByLabel("Renderer", {exact: true});
  assert.equal(await renderer.inputValue(), "export");
  const path = "**/api/previews/composition";
  const requests = [];
  const sample = await image.getAttribute("src");
  // Exercise explicit requests even on hosts without Blender.
  await page.route(path, async (route) => {
    const payload = route.request().postDataJSON();
    requests.push(payload);
    if (payload.render_role !== "export") return route.continue();
    await route.fulfill({ json: { image: sample, archive: "data:application/zip;base64,UEs=" } });
  });
  await renderer.selectOption("preview"); await renderer.selectOption("export");
  assert.equal(requests.length, 0);
  await preview.getByText("Render once", { exact: true }).click();
  const dialog = page.locator(".still-render-dialog");
  await dialog.locator("img").waitFor();
  await dialog.getByText("Close").click();
  for (const label of ["Download PNG", "Export all views (ZIP)"]) {
    await openMenu();
    await Promise.all([page.waitForEvent("download"), preview.getByText(label, { exact: true }).click()]);
  }
  assert.deepEqual(requests.map((r) => [r.render_role, !!r.all]), [
    ["export", false], ["export", false], ["export", true],
  ]);
  assert.equal(await image.getAttribute("src"), sample);
  const refresh = page.waitForRequest(path);
  await preview.getByText("Refresh", { exact: true }).click();
  assert.equal((await refresh).postDataJSON().render_role, "preview");
  await page.unroute(path);
  await openMenu();
  await renderer.selectOption("preview");
  await page.keyboard.press("Escape");
  await preview.getByText("640 × 480 px").waitFor();
  await preview.getByLabel("Full window").click();
  await preview.locator("dialog[open]").waitFor();
  await checkViewControls(preview.locator(".preview-view-controls"));
  await preview.getByLabel("Exit full window").waitFor();
  await checkPreviewFrame(image, true);
  await page.keyboard.press("ArrowRight");
  await strip.getByRole("button", { name: "right", pressed: true }).waitFor();
  await preview.locator("dialog[open]").waitFor();
  await page.keyboard.press("Escape");
  await preview.getByLabel("Full window", { exact: true }).waitFor();
  await strip.getByRole("button", { name: "default" }).click();
  await preview.getByText("640 × 480 px").waitFor();
  const original = await image.getAttribute("src");
  await preview.getByLabel("Rotate right").click();
  await page.waitForFunction((src) => document.querySelector(".composition-stage img").src !== src, original);
  await image.waitFor();
  assert.notEqual(await image.getAttribute("src"), original);
  await preview.getByLabel("Zoom in").click();
  for (const [label, filename] of [
    ["Download PNG", "assembled-line-default.png"],
    ["Export all views (ZIP)", "assembled-line.zip"],
  ]) {
    await openMenu();
    const download = page.waitForEvent("download");
    await preview.getByText(label, { exact: true }).click();
    assert.equal((await download).suggestedFilename(), filename);
    assert.equal(await (await download).failure(), null);
  }
  await preview.getByText("Capture current view").click();
  await editor.getByLabel("Width (mm)", { exact: true }).waitFor();
  await click("Duplicate");
  await preview.getByText("view-1", { exact: true }).waitFor();
  await strip.getByText("view-1", { exact: true }).dragTo(strip.getByText("left", { exact: true }));
  await strip.locator("button").nth(3).filter({ hasText: "view-1" }).waitFor();
  await strip.getByRole("button", { name: "View", exact: true }).click();
  await strip.getByText("view-2", { exact: true }).waitFor();
  await click("Remove view");
  await click("Defaults");
  const width = editor.getByLabel("Width (px)", { exact: true });
  await width.fill("320");
  await width.press("Tab");
  await preview.getByText("320 × 480 px").waitFor();
  await checkPreviewFrame(image, true);
  await width.fill("640");
  await width.press("Tab");
  await preview.getByText("640 × 480 px").waitFor();
  await checkPreviewFrame(image, true);
  await editor.getByLabel("Floor position").selectOption("fixed");
  await editor.getByLabel("Floor Z (mm)").waitFor();
  await click("Instances · 7");
  const cards = editor.locator(".instance-card");
  assert.equal(await cards.count(), 7);
  const x = cards.first().getByLabel("Position X");
  assert.equal(await x.getAttribute("type"), "number");
  await x.focus();
  await preview.getByText(/px · left_block-1/).waitFor();
  await preview.getByLabel("Auto-refresh").uncheck();
  await x.fill("-1.234567");
  await x.press("Enter");
  await preview.getByText(/Draft changed/).waitFor();
  assert.equal(await x.inputValue(), "-1.235");
  await x.focus();
  assert.equal(await x.inputValue(), "-1.234567");
  await x.press("Escape");
  await click("Compact");
  assert.equal(await editor.locator(".instance-summary").count(), 14);
  await cards.first().locator(".instance-summary").first().click();
  assert.equal(await cards.first().locator("input[type=number]").count(), 6);
  await click("Compact");
  const search = editor.getByLabel("Filter instances");
  await search.fill("middle_block");
  assert.equal(await cards.count(), 1);
  await search.clear();
  const handle = cards.first().getByLabel("Drag to reorder");
  await handle.dragTo(editor.locator(".set-brick-insert-zone").nth(2));
  assert.equal(await cards.nth(1).getByLabel("Instance ID").inputValue(), "left_block-1");
  await handle.dragTo(editor.getByText("Add brick"));
  assert.equal(await cards.count(), 8);
  await cards.last().getByLabel("Remove brick").click();
  assert.equal(await cards.count(), 7);
  await click("Add brick");
  await editor.getByText("Instances · 8").waitFor();
  await preview.getByRole("button", { name: "Refresh", exact: true }).click();
  await preview.getByText("640 × 480 px").waitFor();
  await page.locator(".primary-editor-tab").filter({ hasText: "Source" }).click();
  const source = await page.locator(".source-editor").inputValue();
  assert.ok(source.includes("-1.234567"));
  assert.match(source, /type: fixed/);
  assert.match(source, /floor_position: fixed/);
  assert.match(source, /floor_z_mm: 0/);
  assert.match(source, /id: view-1/);
  await page.locator(".editor-actions").getByRole("button", { name: "Revert" }).click();
  await page.locator(".staged-action-modal").getByRole("button", { name: "Revert" }).click();
  await page.locator(".editor-tab.active .editor-tab-close").click();
}
