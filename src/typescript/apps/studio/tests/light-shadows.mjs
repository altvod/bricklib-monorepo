import assert from "node:assert/strict";

export async function testLightShadows(page) {
  await page.locator("#assets-tab").click();
  await page.locator("#asset-type-filter").selectOption("lighting-preset");
  await page.locator(".asset-card").filter({hasText: "default-studio"}).first().click();
  const environment = page.getByRole("combobox", {name: "Environment", exact: true});
  assert.equal(await environment.inputValue(), "current");
  await environment.selectOption("product-studio");
  await page.getByLabel("Orientation", {exact: true}).selectOption("camera");
  await page.getByLabel("Rotation (°)").fill("25");
  await page.getByLabel("Reflection exposure (EV)").fill("-0.5");
  await page.getByLabel("Strip intensity").fill("0.75");
  const lights = page.locator(".light-shadow-fields");
  const size = lights.first().getByLabel("Angular size");
  await size.waitFor();
  assert.equal(await lights.count(), 2);
  assert.equal(await size.inputValue(), "6");
  assert.equal(await lights.last().getByLabel("Cast shadows").isChecked(), false);
  const ambient = page.locator(".light-type-fields-ambient");
  const hemisphere = ambient.getByLabel("Hemisphere strength");
  const reflections = ambient.getByLabel("Environment reflections");
  const occlusion = ambient.getByLabel("Ambient occlusion");
  assert.equal(await hemisphere.inputValue(), "0.65");
  assert.equal(await occlusion.inputValue(), "0.85");
  assert.equal(await reflections.inputValue(), "0.65");
  await reflections.fill("0.35");
  await hemisphere.fill("0");
  await occlusion.fill("0.45");
  await size.fill("12.5");
  await size.blur();
  await lights.first().getByLabel("Cast shadows").uncheck();
  await size.waitFor({state: "detached"});
  await page.locator(".primary-editor-tab", {hasText: "Source"}).click();
  await page.waitForFunction(() => {
    const text = document.querySelector(".source-editor")?.value || "";
    return text.includes("mode: product-studio") && text.includes("orientation: camera") &&
      text.includes("exposure_ev: -0.5") && text.includes("strip_intensity: 0.75") &&
      text.includes("hemisphere_strength: 0") && text.includes("occlusion_strength: 0.45") &&
      text.includes("reflection_strength: 0.35") &&
      text.includes("angular_size_degrees: 12.5") && text.match(/casts_shadows: false/g)?.length === 2;
  });
  await page.locator(".primary-editor-tab", {hasText: "Editor"}).click();
  await lights.first().getByLabel("Cast shadows").check();
  assert.equal(await size.inputValue(), "12.5");
  assert.equal(await environment.inputValue(), "product-studio");
  assert.equal(await page.getByLabel("Rotation (°)").inputValue(), "25");
  assert.equal(await reflections.inputValue(), "0.35");
  assert.equal(await hemisphere.inputValue(), "0");
  assert.equal(await occlusion.inputValue(), "0.45");
}
