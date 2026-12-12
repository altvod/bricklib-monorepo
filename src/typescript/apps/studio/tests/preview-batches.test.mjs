import assert from "node:assert/strict";
import test from "node:test";
import { previewBatches } from "../src/editor/preview-batches.js";

test("manual previews split at cache gaps and at eight steps", () => {
  const steps = [0, 1, 3, 4, 5, 6, 7, 8, 9, 10, 11].map(index => ({ index }));
  const keys = steps.map(step => String(step.index));
  const groups = previewBatches(steps, keys);
  assert.deepEqual(groups.map(group => group.steps.length), [2, 8, 1]);
  assert.deepEqual(groups.flatMap(group => group.keys), keys);
  assert.deepEqual(previewBatches([], []), []);
});
