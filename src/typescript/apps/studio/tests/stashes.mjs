import { checkPreviewFrame } from "./preview-frames.mjs";
import assert from "node:assert/strict";

export async function testStashes(page) {
  for (const kind of ["brick-geometry", "materialized-brick"]) {
    await page.click("#stashes-tab");
    await page.click("#new-stash");
    await page.fill(".stash-form input", "Local parts");
    await page.locator(".stash-form select").first().selectOption(kind);
    await page.click(".stash-form button[type=submit]");
    const editor = page.locator(".stash-editor");
    await editor.getByLabel("Placement").selectOption("square");
    await page.click("#assets-tab");
    const drag = (name) =>
      page
        .locator(".asset-card")
        .and(page.getByRole("button", { name }))
        .first()
        .dragTo(editor.locator(".stash-drop"));
    const geometry = kind === "brick-geometry";
    const block = /^brick-01, /;
    const material = /brick-01-default/;
    await drag(geometry ? material : block);
    assert.equal(await editor.locator(".stash-row").count(), 0);
    await drag(geometry ? block : material);
    await checkPreviewFrame(page.locator(".stash-preview img[src]"), true);
    assert.equal(await editor.getByText("Create set").isDisabled(), geometry);
    await editor.getByRole("button", { name: /^Increase/ }).click();
    const companion = page.locator(".editor-workspace .editor-preview-pane");
    assert.deepEqual(await companion.locator(".preview-mode-tab").allTextContents(), [
      "3D preview",
      "Inventory",
    ]);
    assert.equal(await companion.getByLabel("Auto-refresh").isChecked(), false);
    await companion.getByText("Stale", { exact: true }).waitFor();
    await companion.getByText("Inventory").click();
    assert.equal(await companion.locator(".preview-toolbar").count(), 0);
    assert.equal(await page.locator(".set-inventory-count").innerText(), "×2");
    await page.reload({ waitUntil: "networkidle" });
    assert.equal(await editor.getByLabel("Placement").inputValue(), "square");
    assert.equal(await editor.getByLabel(/Count for/).inputValue(), "2");
    assert.equal(await companion.locator(".preview-mode-tab.active").innerText(), "Inventory");
    await companion.getByText("3D preview").click();
    await page.locator(".stash-preview img[src]").waitFor();
    page.once("dialog", (dialog) => dialog.accept());
    await page.locator(".editor-header .action-button.danger", { hasText: "Delete stash" }).click();
    await editor.waitFor({ state: "detached" });
  }
}

// Use a separate context to leave the workspace and saved example untouched.
export async function testStashOperations(browser, url) {
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.setDefaultTimeout(10000);
  const dialog = page.locator(".stash-form");
  const submit = () => dialog.locator("[type=submit]").click();
  const command = (text) => page.locator(".editor-header").getByText(text, { exact: true }).click();
  const title = page.locator(".editor-header h2");
  const counts = () =>
    page.locator(".stash-row input").evaluateAll((nodes) => nodes.map((n) => n.valueAsNumber));
  try {
    await page.goto(url, { waitUntil: "networkidle" });
    await page.click("#assets-tab");
    await page.locator('.asset-card[aria-label^="set-001,"]').click();
    await page.locator(".set-brick-extra-input").first().fill("1");
    await page.getByText("Export as stash", { exact: true }).click();
    await dialog.getByLabel("Include extras").check();
    await submit();
    await page.locator(".stash-editor").waitFor();
    assert.deepEqual(await counts(), [5, 4, 2]);
    await command("Dematerialize");
    await submit();
    assert.deepEqual(await counts(), [5, 4, 2]);
    await command("Materialize");
    assert.equal(await dialog.locator("[type=submit]").isDisabled(), true);
    assert.match(await dialog.innerText(), /2 of 3/);
    await dialog.getByText("Cancel").click();
    await page
      .locator(".stash-row")
      .last()
      .getByRole("button", { name: /^Remove/ })
      .click();
    await command("Materialize");
    await dialog.getByLabel("Name", { exact: true }).fill("Blue");
    await submit();
    assert.equal(await title.innerText(), "Blue");
    assert.deepEqual(await counts(), [5, 4]);
    await page.click("#stashes-tab");
    await page.locator(".stash-card").filter({ hasText: "Blue" }).click({ button: "right" });
    assert.equal(await page.locator(".stash-menu .action-button.danger").innerText(), "Delete stash");
    await page.locator(".stash-menu").getByText("Copy stash").click();
    assert.equal(await dialog.getByLabel("Name").inputValue(), "Blue copy");
    await submit();
    await page
      .locator(".stash-row")
      .first()
      .getByRole("button", { name: /^Increase/ })
      .click();
    await command("Combine stashes");
    await dialog.getByLabel("Add stash").selectOption({ label: "Blue" });
    await dialog.getByRole("button", { name: "Move earlier Blue", exact: true }).click();
    await submit();
    assert.deepEqual(await counts(), [11, 8]);
    await page
      .locator(".stash-card")
      .and(page.getByRole("button", { name: "Blue", exact: true }))
      .click();
    assert.deepEqual(await counts(), [5, 4]);
    assert.deepEqual(errors, []);
  } finally {
    await page.close();
  }
}
