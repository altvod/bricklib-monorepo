import assert from "node:assert/strict";
import test from "node:test";
import { changeCount, inventory, moveRow, validStash } from "../src/stash-model.js";

const a = { owner: { type: "library", id: "a" }, kind: "brick-geometry", id: "block" };
const b = { ...a, owner: { type: "library", id: "b" } };
test("stash additions preserve order and remove newest copies first", () => {
  let runs = changeCount([], a, 2);
  runs = changeCount(runs, b, 1);
  runs = changeCount(runs, a, 1);
  assert.deepEqual(
    runs.map((r) => r.asset_ref),
    [a, b, a],
  );
  assert.deepEqual(
    inventory(runs).map((r) => r.count),
    [3, 1],
  );
  assert.deepEqual(
    changeCount(runs, a, -2).map((r) => r.count),
    [1, 1],
  );
  assert.equal(changeCount(runs, a, -3)[0].asset_ref, b);
});
test("reject malformed or mixed local stashes", () => {
  const stash = {
    id: "1",
    name: "Parts",
    kind: a.kind,
    placement: "square",
    spacing: 0,
    bricks: changeCount([], a, 1),
  };
  assert(validStash(stash));
  assert(!validStash({ ...stash, kind: "materialized-brick" }));
  assert(!validStash({ ...stash, spacing: -1 }));
  assert(!validStash({ ...stash, bricks: [{ asset_ref: a, count: 1.5 }] }));
});
test("moving an inventory row groups its copies without sorting other bricks", () => {
  const runs = changeCount(changeCount(changeCount([], a, 1), b, 2), a, 3);
  const [first, second] = inventory(runs);
  assert.deepEqual(moveRow(runs, first, null), [second, first]);
});
