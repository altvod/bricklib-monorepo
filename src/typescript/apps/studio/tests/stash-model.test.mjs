import assert from "node:assert/strict";
import test from "node:test";
import { materializationCatalog } from "../src/materialization-catalog.js";
import {
  changeCount,
  inventory,
  moveRow,
  validStash,
  combineRuns,
  convertRuns,
  suggestedName,
  setRuns,
  key,
} from "../src/stash-model.js";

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

test("copy suggestions, ordered combination and mismatched types", () => {
  const s = { id: "1", name: "Box copy", kind: a.kind, bricks: changeCount([], a, 2) };
  const t = { ...s, id: "2", name: "Box copy 2", bricks: changeCount([], b, 1) };
  assert.equal(suggestedName([s, t], "Box copy"), "Box copy 3");
  assert.deepEqual(combineRuns([t, s]), [...t.bricks, ...s.bricks]);
  assert.throws(() => combineRuns([s, s]));
  assert.throws(() => combineRuns([s, { ...t, kind: "materialized-brick" }]));
});
test("set counts, extras and repeated aliases retain order", () => {
  const rows = [
    { count: 0, extra_count: 2 },
    { count: 4, extra_count: 0 },
    { count: 1, extra_count: 3 },
  ];
  assert.deepEqual(
    setRuns(rows, [a, b, a], false).map((r) => r.count),
    [4, 1],
  );
  assert.deepEqual(
    setRuns(rows, [a, b, a], true).map((r) => r.count),
    [2, 4, 4],
  );
});
test("cross-library matching requires exact single material, preserving duplicates and reverse lookup", () => {
  const material = { ...b, kind: "material", id: "blue" };
  function item(id, type) {
    return {
      asset_ref: { ...b, kind: "materialized-brick", id },
      asset_type: "materialized-brick",
      preview: {
        geometry_library_id: "a",
        brick_geometry_id: a.id,
        materialization_type: type,
        assignments: [{ material_ref: material }],
      },
    };
  }
  const items = [item("first", "single"), item("second", "single"), item("multi", "multi")];
  const catalog = materializationCatalog(items, key);
  assert.deepEqual(
    catalog.matches(a, material),
    items.slice(0, 2).map((i) => i.asset_ref),
  );
  assert.deepEqual(catalog.matches(b, material), []);
  assert.deepEqual(catalog.matches(a, { ...material, owner: a.owner }), []);
  const runs = items.map((i) => ({ asset_ref: i.asset_ref, count: 1 }));
  assert.deepEqual(inventory(convertRuns(runs, catalog.geometry)), [{ asset_ref: a, count: 3 }]);
  assert.throws(() => convertRuns(runs, () => undefined));
});
