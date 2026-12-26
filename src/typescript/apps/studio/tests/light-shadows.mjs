import assert from "node:assert/strict";

export async function testLightShadows(page) {
  await page.locator("#assets-tab").click();
  await page.locator("#asset-type-filter").selectOption("lighting-preset");
  await page.locator(".asset-card").filter({hasText: "default-studio"}).first().click();
  const lights = page.locator(".light-shadow-fields");
  const size = lights.first().getByLabel("Angular size");
  await size.waitFor();
  assert.equal(await lights.count(), 2);
  assert.equal(await size.inputValue(), "6");
  assert.equal(await lights.last().getByLabel("Cast shadows").isChecked(), false);
  await size.fill("12.5");
  await size.blur();
  await lights.first().getByLabel("Cast shadows").uncheck();
  await size.waitFor({state: "detached"});
  await page.locator(".primary-editor-tab", {hasText: "Source"}).click();
  await page.waitForFunction(() => {
    const text = document.querySelector(".source-editor")?.value || "";
    return text.includes("angular_size_degrees: 12.5") && text.match(/casts_shadows: false/g)?.length === 2;
  });
  await page.locator(".primary-editor-tab", {hasText: "Editor"}).click();
  await lights.first().getByLabel("Cast shadows").check();
  assert.equal(await size.inputValue(), "12.5");
}
