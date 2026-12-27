import assert from "node:assert/strict";

// Exercise the desktop contract without opening a real application.
export async function testExternalApps(browser, url) {
  const page = await browser.newPage();
  try {
    page.setDefaultTimeout(10000);
    const requests = [];
    const target = {
      id: "inspector", name: "Inspector",
      capabilities: ["brick-geometry", "materialized-brick", "brick-layout", "composition", "composition-bricks"],
    };
    await page.route("**/api/project", async route => {
      const response = await route.fetch();
      await route.fulfill({ response, json: { ...await response.json(), external_apps: [target] } });
    });
    await page.route("**/api/operations", async route => {
      if (route.request().method() === "GET") return route.continue();
      const request = route.request().postDataJSON();
      requests.push(request);
      await route.fulfill({ json: { operation_id: "desktop", status: "succeeded", type: request.type } });
    });
    await page.goto(url, {waitUntil:"networkidle"});
    await page.click("#assets-tab");
    for (const name of [/^brick-01, /, /^brick-01-default, /]) {
      await page.locator(".asset-card").and(page.getByRole("button", { name })).first().click();
      await page.getByRole("button", { name: "Open in Inspector" }).click();
      await page.getByText("Opened in Inspector", {exact:true}).waitFor();
    }
    await page.click("#structure-tab");
    await page.locator(".structure-actions").getByText("Expand all").click();
    await page.locator(".tree-row").filter({hasText:"assembled-line"}).first().click();
    await page.getByLabel("External application and layout").selectOption({index:1});
    await page.getByRole("button", {name:"Open in…", exact:true}).click();
    await page.getByText("Opened in Inspector", {exact:true}).waitFor();
    await page.click("#stashes-tab");
    await page.click("#new-stash");
    await page.fill(".stash-form input", "Export");
    await page.click(".stash-form button[type=submit]");
    const header = page.locator(".editor-mode-stash .editor-header .editor-actions");
    const launch = header.getByRole("button").first();
    assert.equal(await launch.innerText(), "Open in Inspector");
    const footer = page.locator(".stash-editor > .composition-actions");
    assert.deepEqual(await footer.getByRole("button").allTextContents(), [
      "Create set", "Create composition",
    ]);
    assert.ok(await launch.isDisabled());
    await page.getByLabel("Add brick", {exact:true}).selectOption({index:1});
    await launch.click();
    await page.getByText("Opened in Inspector", {exact:true}).waitFor();
    assert.ok(requests.every(r => r.application_id === target.id && r.type === "open-external-app"));
    assert.deepEqual(requests.map(r => r.scene.kind),
      ["brick-geometry", "materialized-brick", "composition-bricks", "brick-layout"]);
    assert.equal(requests.at(-1).scene.bricks[0].count, 1);
  } finally {
    await page.close();
  }
}
