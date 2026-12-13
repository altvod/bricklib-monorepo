import assert from "node:assert/strict";

// Exercise Studio on an unsaved draft. The example on disk is never updated.
export async function testManualEditor(page) {
  await page.locator("#assets-tab").click();
  await page.locator(".asset-card").filter({ hasText: "three-block-line" }).first().click();
  const editor = page.locator(".manual-editor");
  const button = (name) => editor.getByRole("button", { name, exact: true });
  const tab = (name) => page.locator(".primary-editor-tab").filter({ hasText: name }).click();
  const click = (name) => button(name).click();
  const tile = (name) => editor.locator(".me-tile").filter({ hasText: name }).first().click();
  const end = async () => {
    await click("End step");
    await editor.getByText("Choose an action to build this step.").waitFor();
  };
  const draft = "id = $$three-block-line\n";
  await tab("Source");
  await page.locator(".source-editor").fill(draft);
  await tab("Editor");
  await click("New");
  await tile("brick-01-default");
  await click("Cancel");
  await tab("Source");
  assert.equal(await page.locator(".source-editor").inputValue(), draft);
  await tab("Editor");
  await click("New");
  await tile("brick-01-default");
  await click("Confirm");
  await editor.locator(".me-image img").waitFor();
  await editor.locator(".me-rendering").waitFor({ state: "detached" });
  assert.ok(await button("Connect").isEnabled());
  const gizmo = editor.locator(".preview-view-controls");
  const controls = gizmo.getByRole("button");
  assert.equal(await controls.count(), 7);
  for (const control of await controls.all()) {
    await control.hover();
    const label = await control.getAttribute("aria-label");
    assert.ok(label);
    assert.equal(await control.evaluate(b => getComputedStyle(b, "::after").content), JSON.stringify(label));
  }
  await page.mouse.move(0, 0);
  await button("Rotate left").press("Shift+Tab");
  assert.equal(await button("Tilt up").evaluate(b => getComputedStyle(b, "::after").content), '"Tilt up"');
  await editor.locator(".me-image").press("x");
  assert.equal(await button("X-ray").getAttribute("aria-pressed"), "true");
  await page.keyboard.press("x");
  assert.equal(await button("X-ray").getAttribute("aria-pressed"), "false");
  await click("Rotate right");
  await editor.locator(".me-rendering").waitFor({ state: "detached" });
  await click("Reset view");
  await editor.locator(".me-rendering").waitFor({ state: "detached" });
  await editor.locator(".me-image img").click();
  await editor.locator(".me-tile.chosen").waitFor({ timeout: 5000 });
  await click("Isolate selected brick");
  await click("X-ray");
  await click("Reset view");
  assert.equal(await gizmo.locator('[aria-pressed="true"]').count(), 2);
  assert.ok(await button("Confirm").isEnabled());
  await click("Isolate selected brick");
  await click("X-ray");
  await click("Cancel");
  async function connect(which, port, part, other, orientation = 0, staged = false) {
    console.log("Connecting", part, port, other);
    await click("Connect");
    await editor.locator(".me-tile:enabled").nth(which).click();
    await click("Confirm");
    await tile(new RegExp("^" + port + "$"));
    if (staged) {
      await editor.locator(".me-image img").waitFor();
      await editor.locator(".me-rendering").waitFor({ state: "detached" });
      assert.equal(await editor.locator(".me-note").innerText(), "");
    }
    await click("Confirm");
    await tile(part);
    await tile(new RegExp("^" + other + "$"));
    await click("Confirm");
    if (orientation)
      await editor.getByLabel("Orientation", { exact: true }).selectOption(String(orientation));
    if (staged) await editor.getByLabel("Attachment", { exact: true }).selectOption("default");
    await click("Confirm");
  }
  async function finish() {
    await end();
    await click("Continue");
    await click("Confirm");
  }
  await connect(0, "right", "brick-02", "bottom", 0, true);
  await click("Connect");
  assert.equal(await editor.locator(".me-tile:disabled").count(), 1);
  assert.equal(await editor.locator(".me-tile:enabled").count(), 1);
  await click("Cancel");
  await finish();
  await end();
  await connect(0, "top", "brick-01", "left", 4);
  await connect(0, "right", "brick-02", "bottom");
  await connect(0, "top", "brick-01", "left", 4);
  await end();
  // The intervening connector now has both ends occupied.
  await connect(1, "top", "brick-02", "bottom");
  await end();
  await connect(0, "top", "brick-03", "bottom", 1, true);
  await finish();
  await click("More");
  await click("Check buffer empty");
  await click("Confirm");
  await end();
  await click("Repeat");
  await editor.getByLabel("Additional copies").fill("2");
  await click("Confirm");
  await click("Undo");
  await click("Redo");
  await tab("Source");
  const text = await page.locator(".source-editor").inputValue();
  assert.equal((text.match(/= step \{/g) || []).length, 7);
  assert.doesNotMatch(text, /_parts|rotate\(/);
  assert.match(text, /repeat\(.*?, 2\)/);
  assert.equal((text.match(/continue_enactment\(/g) || []).length, 2);
  console.log("Built the seven-step manual with the port wizard.");

  // Simulate a materialized brick without port definitions on a fresh draft.
  await page.locator(".source-editor").fill(draft + "\n");
  await tab("Editor");
  await click("New");
  await editor.locator(".me-tile").first().waitFor();
  await page.route("**/api/manuals/edit", async route => {
    const response = await route.fetch();
    const context = await response.json();
    for (const brick of context.bricks) brick.ports = [];
    await route.fulfill({ response, json: context });
  }, { times: 1 });
  await tile("brick-01-default");
  await click("Confirm");
  await click("Connect");
  await editor.getByText(/No placed brick with a free port/).waitFor();
  assert.ok(await button("Confirm").isDisabled());
  await click("Cancel");
}
