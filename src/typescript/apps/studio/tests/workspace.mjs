import assert from "node:assert/strict";

// Use unsaved example drafts. Capture reference images only on an explicit request.
export async function testWorkspace(page) {
  const snapshot = async (name) => {
    if (!process.env.STUDIO_REFERENCE_IMAGES) return;
    await page.mouse.move(0, 0);
    await page.screenshot({path: `docs/public/reference/studio/${name}.png`});
  };
  await page.setViewportSize({width: 1440, height: 900});
  await page.locator("#assets-tab").click();
  const open = async (label) => page.locator(".asset-card").and(page.getByRole("button", {name: label})).click();
  await open(/^brick-01, .*brick-geometry$/);
  const preview = page.locator(".editor-preview-pane");
  await preview.locator(".asset-preview-image").first().waitFor();
  await page.locator("#asset-type-filter").selectOption("transform-template");
  await page.locator(".asset-card").filter({hasText: "rotate-quarter-z"}).waitFor();
  await snapshot("geometry");
  const add = page.locator(".transformation-step-add-box").first();
  const hint = page.locator(".studio-hint");
  await add.locator("button").first().focus();
  await hint.waitFor();
  assert.match(await hint.innerText(), /template/);
  await page.keyboard.press("Escape");
  await hint.waitFor({state: "hidden"});
  await page.locator(".asset-card").filter({hasText: "rotate-quarter-z"}).dragTo(add);
  const stale = preview.getByText("Stale", {exact: true});
  await stale.waitFor();
  const auto = preview.getByLabel("Auto-refresh");
  assert.equal(await auto.isChecked(), false);
  await preview.getByRole("button", {name: "Refresh", exact:true}).click();
  await stale.waitFor({state: "hidden"});
  assert.equal(await auto.isChecked(), false);
  await page.locator(".primary-editor-tab", {hasText: "Source"}).click();
  const source = page.locator(".source-editor");
  assert.match(await source.inputValue(), /rotation/);
  await auto.check();
  await source.fill((await source.inputValue()) + "\n# check focus");
  await stale.waitFor();
  await stale.waitFor({state:"hidden"});
  assert.equal(await source.evaluate(node => node === document.activeElement), true);
  await source.fill((await source.inputValue()) + "\n# manual");
  await auto.uncheck();
  await page.waitForTimeout(800);
  assert.ok(await stale.isVisible());

  await page.locator("#asset-type-filter").selectOption("");
  await open(/^default-trimetric, .*scene-preset$/);
  const shape = preview.locator(".preview-shape-button");
  await shape.click();
  await preview.locator(".asset-preview-image").first().waitFor();
  assert.match(await shape.getAttribute("aria-label"), /Sphere.*dodecahedron/);
  await snapshot("scene");

  await open(/^three-block-line-guide, .*video$/);
  const clips = page.locator(".video-clip-editor");
  await clips.first().waitFor();
  const count = await clips.count();
  const handle = clips.first().getByRole("button", {name:"Reorder or copy clip"});
  // Start the drag before scrolling. The source and target can be several screens apart.
  const target = page.getByRole("button", {name: "Add hold"});
  await handle.hover();
  const start = await handle.boundingBox();
  await page.mouse.down();
  await page.mouse.move(start.x + start.width + 10, start.y + 12, {steps: 5});
  await target.scrollIntoViewIfNeeded();
  const end = await target.boundingBox();
  await page.mouse.move(end.x + 5, end.y + 5, {steps: 5});
  await page.mouse.up();
  await clips.nth(count).waitFor();
  assert.equal(await clips.count(), count + 1);
  assert.equal(await clips.last().locator(".document-section-header input").first().inputValue(), "title-copy");
  await open(/^block-socket, .*connection-port$/);
  const enactments = page.locator(".connection-port-enactment");
  const addEnactment = page.getByRole("button", {name: "Add enactment"});
  await addEnactment.click();
  const original = await enactments.count();
  const copy = enactments.last().getByRole("button", {name: "Reorder or copy enactment"});
  await copy.press("Enter");
  await enactments.nth(original).waitFor();
  assert.match(await enactments.last().locator(".connection-port-enactment-name-input").inputValue(), /-copy/);
  await copy.press("ArrowUp");
  await page.waitForFunction(() => document.querySelector(".connection-port-enactment-name-input")?.value === "enactment-copy");

  // A transient failure must be retryable without changing draft text or clearing all caches.
  let attempts = 0;
  await page.route("**/api/previews/document/draft", route => {
    attempts++;
    return route.fulfill({json: attempts === 1
      ? {status: "error", message: "Test preview unavailable"}
      : {status: "ready", pages: []}});
  });
  await open(/^instruction-book, .*document$/);
  await preview.getByText("Test preview unavailable").waitFor();
  await preview.getByRole("button", {name: "Refresh", exact: true}).click();
  await preview.getByText("Document has no pages.").waitFor();
  assert.equal(attempts, 2);
  await page.unroute("**/api/previews/document/draft");
  console.log("Verified draft refresh, drag and drop, hints, preview shapes, clip and enactment copies, and document retry.");
}
