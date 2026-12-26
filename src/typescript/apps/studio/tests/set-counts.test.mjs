import assert from "node:assert/strict";
import test from "node:test";
import { calculateCounts } from "../src/set-counts.js";

const bricks = [4, 5, 2].map(count => ({ count, extraCount: "20" }));
const usage = new Map([["house", { a: 3, b: 6 }], ["tower", { a: 4, b: 1 }]]);
const keys = ["a", "b", "c"];

test("weighted simultaneous builds share inventory across alternatives", () => {
  const groups = [new Map([["house", 2], ["tower", 1]]), new Map([["tower", 3]])];
  const result = calculateCounts(bricks, keys, groups, usage, true);
  assert.deepEqual(result.rows.map(row => row.quantities), [[10, 12], [13, 3], [0, 0]]);
  assert.deepEqual(result.counts, [12, 13, 0]);
});

test("extras never offset shortages and unused types can go to zero", () => {
  const groups = [new Map([["house", 1]])];
  assert.deepEqual(calculateCounts(bricks, keys, groups, usage, false).counts, [4, 6, 2]);
  assert.deepEqual(calculateCounts(bricks, keys, groups, usage, true).counts, [3, 6, 0]);
  assert.equal(bricks[2].extraCount, "20");
});

test("pool aliases, reduce from the end and add to the first", () => {
  const groups = [new Map([["house", 2]])];
  const pooled = ["a", "a", "b"];
  const first = calculateCounts(bricks, pooled, groups, usage, true);
  assert.deepEqual(first.counts, [4, 2, 12]);
  const applied = first.counts.map(count => ({ count }));
  assert.deepEqual(calculateCounts(applied, pooled, groups, usage, true).counts, first.counts);
});
