// Keep adjacent assembly states together and preserve each step's cache key.
export function previewBatches(steps, keys) {
  const batches = [];
  steps.forEach((step, index) => {
    let batch = batches.at(-1);
    if (!batch || batch.steps.length === 8 || batch.steps.at(-1).index + 1 !== step.index) {
      batch = { steps: [], keys: [] };
      batches.push(batch);
    }
    batch.steps.push(step);
    batch.keys.push(keys[index]);
  });
  return batches;
}
