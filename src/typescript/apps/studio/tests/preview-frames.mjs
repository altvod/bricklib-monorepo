import assert from "node:assert/strict";

// Compare the visible frame and image content boxes with the actual bitmap.
// Allow subpixel rounding of the shorter dimension on small thumbnails.
export async function checkPreviewFrame(locator, parent = false, retries = 2) {
  await locator.waitFor();
  const size = await locator.evaluate(async (image, parent) => {
    if (image instanceof HTMLImageElement) await image.decode();
    if (!image.isConnected) return null;
    const elements = parent ? [image, image.parentElement] : [image];
    return {
      width: image.naturalWidth ?? image.width,
      height: image.naturalHeight ?? image.height,
      boxes: elements.map(element => [element.clientWidth, element.clientHeight]),
    };
  }, parent);
  // A new response may replace the thumbnail while the old bitmap decodes.
  if (!size && retries) return checkPreviewFrame(locator, parent, retries - 1);
  assert.ok(size, "Preview was detached while decoding");
  const {width, height, boxes} = size;
  for (const [w, h] of boxes) {
    assert.ok(width && height && w && h && Math.abs(w * height - h * width) <= Math.max(width, height),
      `${locator} expected ${width} × ${height} proportions, got ${w} × ${h}`);
  }
}
