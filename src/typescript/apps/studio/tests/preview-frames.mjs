import assert from "node:assert/strict";

// Compare the visible frame and image content boxes with the actual bitmap.
// Allow subpixel rounding of the shorter dimension on small thumbnails.
export async function checkPreviewFrame(locator, parent = false) {
  await locator.waitFor();
  const { width, height, boxes } = await locator.evaluate(async (image, parent) => {
    if (image instanceof HTMLImageElement) await image.decode();
    const elements = parent ? [image, image.parentElement] : [image];
    return {
      width: image.naturalWidth ?? image.width,
      height: image.naturalHeight ?? image.height,
      boxes: elements.map(element => [element.clientWidth, element.clientHeight]),
    };
  }, parent);
  for (const [w, h] of boxes) {
    assert.ok(width && height && w && h && Math.abs(w * height - h * width) <= Math.max(width, height),
      `${locator} expected ${width} × ${height} proportions, got ${w} × ${h}`);
  }
}
