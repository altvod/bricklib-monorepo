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
    await page.locator(".stash-preview img[src]").waitFor();
    assert.equal(await editor.getByText("Create set").isDisabled(), geometry);
    await editor.getByRole("button", { name: /^Increase/ }).click();
    await page.locator(".stash-preview").getByText("Inventory").click();
    assert.equal(await page.locator(".set-inventory-count").innerText(), "×2");
    await page.reload({ waitUntil: "networkidle" });
    assert.equal(await editor.getByLabel("Placement").inputValue(), "square");
    assert.equal(await editor.getByLabel(/Count for/).inputValue(), "2");
    await page.locator(".stash-preview img[src]").waitFor();
    page.once("dialog", (dialog) => dialog.accept());
    await editor.getByText("Delete stash").click();
    await editor.waitFor({ state: "detached" });
  }
}
