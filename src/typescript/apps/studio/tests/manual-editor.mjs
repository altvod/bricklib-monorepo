import { checkPreviewFrame } from "./preview-frames.mjs";
import { checkViewControls } from "./view-controls.mjs";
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
  const chosen = editor.locator(".me-tile.chosen");
  const enabled = editor.locator(".me-tile:enabled");
  const end = async () => {
    await click("End step");
    await editor.getByText("Choose an action to build this step.").waitFor();
  };
  await tab("Editor");
  await click("Compile manual");
  const compile = page.locator(".manual-export-dialog");
  await compile.getByLabel("Export renderer").selectOption({label:"standard"});
  const bundle = page.waitForEvent("download", {timeout:90000});
  await compile.getByText("Download ZIP").click();
  assert.equal((await bundle).suggestedFilename(), "manual.zip");
  const draft = "id = $$three-block-line\n";
  await tab("Source");
  const summary = page.locator(".bams-step > summary").first();
  await summary.click();
  await checkPreviewFrame(page.locator(".bams-step[open] .bams-step-preview-image").first(), true);
  await summary.click();
  const mode = page.locator(".bams-companion-section").getByLabel("Auto-refresh");
  await mode.check();
  await page.locator(".source-editor:read-write").fill(draft + "# pending");
  await mode.uncheck();
  await page.waitForTimeout(800);
  assert.ok(await page.locator(".bams-step-status.stale").isVisible());
  await page.locator(".source-editor:read-write").fill(draft);
  await tab("Editor");
  await click("New");
  await checkDefault();
  await checkPreviewFrame(editor.locator(".me-tile img[src]").first());
  await click("Deselect");
  assert.ok(await button("Confirm").isDisabled());
  await editor.getByLabel("Search").fill("no-match");
  assert.equal(await chosen.count(), 0);
  assert.ok(await button("Confirm").isDisabled());
  await editor.getByLabel("Search").fill("brick-01");
  await checkDefault();
  await page.keyboard.press("Enter");
  await editor.getByText("Review", {exact: true}).waitFor();
  await click("← Back");
  assert.equal(await editor.getByLabel("Search").inputValue(), "brick-01");
  await checkDefault();
  await chosen.click();
  await editor.getByText("Review", {exact: true}).waitFor();
  await click("Cancel");
  await tab("Source");
  assert.equal(await page.locator(".source-editor").inputValue(), draft);
  await tab("Editor");
  await click("New");
  await tile("brick-01-default");
  await click("Confirm");
  await checkPreviewFrame(editor.locator(".me-image img[src]"), true);
  await editor.locator(".me-rendering").waitFor({ state: "detached" });
  assert.ok(await button("Connect").isEnabled());
  const steps = page.locator(".bams-companion-section");
  const auto = steps.getByLabel("Auto-refresh");
  assert.equal(await auto.isChecked(), false);
  await steps.locator(".bams-step-status.stale").waitFor();
  await steps.getByRole("button", {name: "Refresh", exact: true}).click();
  await steps.locator(".bams-step-status.stale").waitFor({state: "hidden"});
  await steps.locator(".bams-step-status.loading").waitFor({state: "hidden"});
  if (process.env.STUDIO_REFERENCE_IMAGES) {
    await page.mouse.move(0, 0);
    await page.screenshot({path: "docs/public/reference/studio/manual.png"});
  }
  const gizmo = editor.locator(".preview-view-controls");
  await checkViewControls(gizmo);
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
  const scene = editor.locator(".me-image");
  const ready = () => editor.locator(".me-rendering").waitFor({ state: "detached" });
  const background = async () => {
    await ready();
    await scene.click({ position: { x: 8, y: 120 } });
  };
  const cleared = async () => {
    assert.equal(await editor.locator(".me-tile.chosen").count(), 0);
    assert.ok(await button("Deselect").isDisabled());
    assert.ok(await button("Confirm").isDisabled());
  };
  await ready();
  const rect = await scene.boundingBox();
  await page.mouse.move(rect.x + 8, rect.y + 120);
  await page.mouse.down();
  await page.mouse.move(rect.x + 50, rect.y + 140);
  await page.mouse.up();
  assert.ok(await button("Confirm").isEnabled());
  const transform = await scene.locator("img").evaluate(img => img.style.transform);
  await background();
  await cleared();
  await ready();
  assert.equal(await scene.locator("img").evaluate(img => img.style.transform), transform);
  await click("Reset view");
  await ready();
  await scene.locator("img").click();
  await ready();
  await scene.locator("img").click();
  await cleared();
  const firstTile = editor.locator(".me-tile").first();
  await firstTile.click();
  await editor.getByLabel("Find").fill("brick");
  await editor.locator(".me-grid").click({ position: { x: 1, y: 1 } });
  await cleared();
  assert.equal(await editor.getByLabel("Find").inputValue(), "brick");
  await firstTile.click();
  await firstTile.click();
  await cleared();
  await firstTile.click();
  await page.keyboard.press("Escape");
  await cleared();
  await page.keyboard.press("Escape");
  await button("Connect").waitFor();
  await click("Connect");
  let position;
  for (const stage of ["Base brick", "Base port", "Inventory", "Moving port", "Review"]) {
    await editor.locator(".me-bar strong").filter({hasText: stage}).waitFor();
    await button("Confirm").and(editor.locator(":enabled")).waitFor();
    const box = await button("Confirm").boundingBox();
    position ??= box;
    assert.deepEqual(box, position);
    if (stage !== "Review") await page.keyboard.press("Enter");
  }
  await click("Cancel");
  async function checkDefault() {
    await chosen.waitFor();
    assert.equal(await chosen.innerText(), await enabled.first().innerText());
    assert.ok(await button("Confirm").isEnabled());
  }
  async function selectTile(target) {
    if (!(await target.evaluate(node => node.classList.contains("chosen")))) await target.click();
  }
  async function connect(which, port, part, other, orientation = 0, staged = false) {
    console.log("Connecting", part, port, other);
    await click("Connect");
    await checkDefault();
    await selectTile(enabled.nth(which));
    await click("Confirm");
    await checkDefault();
    await selectTile(enabled.filter({hasText: new RegExp("^" + port + "$")}));
    if (staged) {
      await editor.locator(".me-image img").waitFor();
      await editor.locator(".me-rendering").waitFor({ state: "detached" });
      assert.equal(await editor.locator(".me-note").innerText(), "");
    }
    await click("Confirm");
    await editor.getByLabel("Search").waitFor();
    await checkDefault();
    await tile(part);
    await selectTile(enabled.filter({hasText: new RegExp("^" + other + "$")}));
    await click("Confirm");
    if (orientation)
      await editor.getByLabel("Orientation", { exact: true }).selectOption(String(orientation));
    assert.equal(await button("Immediate").getAttribute("aria-pressed"), "true");
    if (staged) {
      await click("Enact");
      await editor.getByLabel("Enactment name (optional)").waitFor();
    }
    await click("Confirm");
  }
  async function finish() {
    await end();
    assert.equal(await button("Connect").isDisabled(), true);
    assert.ok(await button("Rotate").isDisabled());
    assert.ok(await button("Repeat").isDisabled());
    await click("Continue all enactments");
    await click("Confirm");
  }
  await connect(0, "right", "brick-02", "bottom", 0, true);
  assert.equal(await button("Continue all enactments").count(), 0);
  await click("Connect");
  assert.equal(await editor.locator(".me-tile:disabled").count(), 1);
  assert.equal(await editor.locator(".me-tile:enabled").count(), 1);
  await click("Cancel");
  await finish();
  await end();
  await connect(0, "top", "brick-01", "left", 4);
  await click("Connect");
  await click("Confirm");
  await selectTile(enabled.filter({hasText: /^right$/}));
  await click("Confirm");
  await editor.getByLabel("Search").waitFor();
  await checkDefault();
  assert.match(await chosen.innerText(), /brick-02/);
  await page.keyboard.press("Enter");
  assert.equal(await enabled.first().innerText(), "top");
  assert.equal(await chosen.innerText(), "bottom");
  await click("Confirm");
  await click("Confirm");
  await connect(0, "top", "brick-01", "left", 4);
  await end();
  // The intervening connector now has both ends occupied.
  await connect(1, "top", "brick-02", "bottom");
  await end();
  await connect(0, "top", "brick-03", "bottom", 1, true);
  await click("End step & continue all");
  await click("Confirm");
  await click("More");
  await click("Check buffer empty");
  await click("Confirm");
  assert.ok(await button("Connect").isDisabled());
  await click("Rotate");
  await editor.getByLabel("Degrees", {exact: true}).fill("90");
  await click("Confirm");
  await click("Repeat");
  await editor.getByLabel("Additional copies").fill("2");
  await click("Confirm");
  await click("Undo");
  await click("Redo");
  await tab("Source");
  const text = await page.locator(".source-editor").inputValue();
  assert.equal((text.match(/= step \{/g) || []).length, 6);
  assert.doesNotMatch(text, /_parts/);
  assert.match(text, /continue_all_enactments\(\)[^}]*rotate\(.*90 deg/);
  assert.equal((text.match(/^ +enact\(/gm) || []).length, 2);
  assert.match(text, /repeat\(.*?, 2\)/);
  assert.equal((text.match(/continue_all_enactments\(/g) || []).length, 2);
  console.log("Continued, rotated and repeated in the same step.");

  // The two pins on the copy line up with the two blocks on the original.
  await page.locator(".source-editor").fill(draft + `
frame = step {
    left = allocate($$brick-01-default)
    body = new_subassembly(left)
    bridge = allocate($$brick-02-default)
    connect(left@right, bridge@bottom, discrete_rotation(0))
    right = allocate($$brick-01-default)
    connect(bridge@top, right@left, discrete_rotation(4))
}
copy = step {
    frame.body { a = frame.left; b = frame.right }
    other = repeat(frame.body, 1)
}
pins = step {
    first = allocate($$brick-02-default)
    connect(copy.other.b@bottom, first@top, discrete_rotation(0))
    second = allocate($$brick-02-default)
    connect(copy.other.a@bottom, second@top, discrete_rotation(0))
}
`);
  await tab("Editor");
  await editor.getByLabel("Current subassembly").selectOption({ label: "frame.body" });
  await click("Connect");
  await selectTile(enabled.filter({hasText: "frame.body.a"}));
  await click("Confirm");
  await selectTile(enabled.filter({hasText: /^top$/}));
  await click("Confirm");
  await editor.getByLabel("Search").fill("brick-02");
  await editor.getByLabel("Order").selectOption("Name");
  assert.equal(await firstTile.innerText(), "Subassembly…");
  assert.match(await chosen.innerText(), /brick-02/);
  await tile("brick-02");
  // The latest pin used top. The earlier bridge used bottom.
  assert.equal(await chosen.innerText(), "top");
  await click("← Back");
  await firstTile.click();
  await click("← Back");
  assert.equal(await editor.getByLabel("Search").inputValue(), "brick-02");
  await firstTile.click();
  await tile("copy.other");
  await checkDefault();
  await click("Deselect");
  await cleared();
  await tile("first");
  await click("Confirm");
  assert.equal(await editor.locator(".me-tile.chosen").innerText(), "bottom");
  await page.keyboard.press("Escape");
  await cleared();
  await click("Rotate right");
  await cleared();
  await click("Reset view");
  await tile(/^bottom$/);
  await click("Confirm");
  await editor.getByLabel("Orientation", { exact: true }).selectOption("4");
  await button("Add matching pairs").and(editor.locator(":enabled")).waitFor();
  assert.equal(await editor.locator(".me-pair").count(), 1);
  await click("Add matching pairs");
  await editor.getByText("Added 1 matching pair.").waitFor();
  assert.equal(await editor.locator(".me-pair").count(), 2);
  assert.equal(await editor.getByLabel("Pair orientation").inputValue(), "4");
  await background();
  assert.equal(await editor.locator(".me-pair .chosen").count(), 0);
  assert.equal(await editor.locator(".me-pair").count(), 2);
  assert.ok(await button("Confirm").isEnabled());
  await click("Add matching pairs");
  await editor.getByText(/No additional matching pairs/).waitFor();
  await click("Clear suggested pairs");
  await click("Add port pair");
  await click("Use pair");
  await click("Add matching pairs");
  await editor.getByText(/No additional matching pairs/).waitFor();
  assert.equal(await editor.locator(".me-pair").count(), 2);
  await click("Confirm");
  await tab("Source");
  assert.match(await page.locator(".source-editor").inputValue(), /connect\(\[.*@top, .*@top\]/);
  console.log("Matched and confirmed a second port pair.");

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

export async function testSetQuantities(page) {
  await page.locator("#assets-tab").click();
  await page.locator("#asset-type-filter").selectOption("");
  await page.locator(".asset-card").filter({ hasText: "set-001-three-block-line" }).first().click();
  const tab = (name) => page.locator(".primary-editor-tab").filter({ hasText: name }).click();
  const editor = page.locator(".manual-editor");
  const click = (name) => editor.getByRole("button", { name, exact: true }).click();
  const toggle = editor.getByLabel("Ignore set quantities");
  await tab("Source");
  await page.locator(".source-editor:read-write").fill(
    "id = $$set-001-three-block-line\nparts = step {\n" +
    [1, 2, 3, 4].map(i => "    b" + i + " = allocate($block)\n").join("") + "}\n",
  );
  await tab("Editor");
  await toggle.waitFor();
  assert.equal(await toggle.isChecked(), false);
  await click("More");
  await click("Allocate");
  await editor.getByText("connector × 4").waitFor();
  const block = editor.locator(".me-tile").filter({ hasText: /^block/ });
  assert.equal(await block.count(), 0);
  await toggle.check();
  await block.getByText("4 / 4").waitFor();
  assert.ok(await block.evaluate(node => node.classList.contains("chosen")));
  await click("Confirm");
  await click("Confirm");
  await click("Usage");
  const row = editor.locator(".me-usage .me-over");
  await row.waitFor();
  assert.deepEqual(await row.locator("th, td").allTextContents(), ["block", "5", "4", "1"]);
  await click("Cancel");
  await toggle.uncheck();
  await click("New");
  await editor.getByText("connector × 4").waitFor();
  assert.equal(await block.count(), 0);
  const selected = editor.locator(".me-tile.chosen");
  const buffered = editor.locator(".me-grid").first().locator(".me-tile");
  assert.equal(await buffered.count(), 5);
  assert.equal(await selected.innerText(), await buffered.first().innerText());
  const second = await buffered.nth(1).innerText();
  await buffered.nth(1).click();
  await editor.getByText("Review", { exact: true }).waitFor();
  await click("← Back");
  assert.equal(await selected.innerText(), second);
  await click("Cancel");
  await tab("Source");
  assert.equal((await page.locator(".source-editor").inputValue()).match(/allocate\(\$block\)/g).length, 5);
  console.log("Exceeded set stock, checked usage and restored limits.");
}
