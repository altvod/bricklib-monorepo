import assert from "node:assert/strict";

export async function testStudioConfig(page) {
  const requests = [];
  page.on("request", request => {
    const url = new URL(request.url());
    if (url.pathname === "/api/config-files/content") requests.push(url.searchParams.get("kind"));
  });
  await page.evaluate(() => {
    localStorage.setItem("bricklib-editor-workspace", JSON.stringify({
      tabs: [
        {scope: "config-file", config_ref: {kind: "project-config", id: "project"}},
        {scope: "project-file", file_ref: {kind: "orchestration-config", id: "orchestration"}},
        {scope: "config-file", title: "cli.yaml", config_ref: {kind: "cli-config", id: "cli"}},
      ],
    }));
  });
  await page.reload({waitUntil: "networkidle"});
  assert.deepEqual(requests, ["cli-config"]);
  assert.deepEqual(await page.locator(".editor-tab-title").allTextContents(), ["cli.yaml"]);
  await page.locator("#structure-tab").click();
  await page.locator(".structure-actions").getByText("Expand all").click();
  await page.locator(".tree-row").filter({hasText:"studio.yaml"}).first().click();
  const tab = name => page.locator(".primary-editor-tab").getByText(name, {exact:true});
  const compositionRow = page.locator(".companion-section").filter({hasText: "Composition"});
  const composition = compositionRow.locator(".structured-field").first();
  await compositionRow.getByText("Preview renderer", {exact:true}).waitFor();
  await compositionRow.getByText("Export renderer", {exact:true}).waitFor();
  await composition.getByRole("button", {name: "Clear asset reference"}).click();
  await composition.getByText("Use default (default-trimetric)").waitFor();
  await composition.getByRole("button", {name: "Replace asset reference"}).click();
  await composition.getByText("default-trimetric-flat", {exact: true}).click();
  const profile = page.locator(".companion-section").filter({hasText:"Brick Profile"}).locator(".structured-field").first();
  const value = profile.locator(".editable-asset-reference-value");
  await value.waitFor({timeout:5000});
  assert.equal(await value.textContent(), "default-trimetric-flat");
  await profile.getByRole("button", {name:"Clear asset reference"}).click();
  await profile.getByText("Use default (default-trimetric)").waitFor();
  await profile.getByRole("button", {name:"Replace asset reference"}).click();
  await profile.getByPlaceholder("Filter presets").fill("trimetric");
  await profile.getByText("default-trimetric", {exact:true}).click();
  await tab("Source").click();
  const source = page.locator(".source-editor");
  assert.match(await source.inputValue(), /brick_profile:\s+scene_preset_id: default-trimetric\n/);
  assert.match(await source.inputValue(), /composition:\s+scene_preset_id: default-trimetric-flat/);
  assert.doesNotMatch(await source.inputValue(), /scattering:/);
  const original = await source.inputValue();
  await source.fill("version: 9");
  await tab("Editor").click();
  await page.getByText(/Invalid studio.yaml/).first().waitFor();
  await source.fill(original.replace("brick_profile:\n  scene_preset_id: default-trimetric", "brick_profile:\n  scene_preset_id: default-trimetric-flat"));
  await tab("Editor").click();
  await value.waitFor();
  assert.equal(await value.textContent(), "default-trimetric-flat");
}
