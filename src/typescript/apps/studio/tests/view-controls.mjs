import assert from "node:assert/strict";

// Check computed styles, including host overrides and the boxes around action groups.
export async function checkViewControls(overlay) {
  await overlay.waitFor();
  const chrome = () => overlay.evaluate((root) => {
    const visible = [];
    for (const element of [root, ...root.querySelectorAll("div, button")]) {
      const css = getComputedStyle(element);
      const hasBorder = ["Top", "Bottom", "Left", "Right"].some((side) =>
        parseFloat(css["border" + side + "Width"]) && css["border" + side + "Color"] !== "rgba(0, 0, 0, 0)");
      if (hasBorder || css.backgroundColor !== "rgba(0, 0, 0, 0)" ||
          css.backgroundImage !== "none" || css.boxShadow !== "none" || css.opacity !== "1") {
        visible.push(element.className);
      }
    }
    return visible;
  });
  assert.deepEqual(await chrome(), []);
  const button = overlay.getByRole("button").last();
  await button.hover();
  assert.deepEqual(await chrome(), []);
  assert.equal(await button.evaluate((b) => getComputedStyle(b, "::after").content),
    JSON.stringify(await button.getAttribute("aria-label")));
  await overlay.page().mouse.move(0, 0);
}
