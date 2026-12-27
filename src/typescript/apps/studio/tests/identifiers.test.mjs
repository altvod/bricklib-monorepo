import assert from "node:assert/strict";
import test from "node:test";
import { violations } from "../../../../../tools/architecture/identifiers.mjs";

test("Studio references cannot embed names or infer related assets", () => {
  for (const source of [
    'const scenePresetId = "magic"',
    'preset.asset_id === "preferred"',
    'const draft = { scenePresetId: id ? `${id}-flat` : "" }',
    'findKnownAssetByTypeAndId("scene-preset", "magic")',
  ]) assert.equal(violations("sample.js", source).length, 1, source);
  assert.deepEqual(violations("sample.js", 'const scenePresetId = defaults.scene_preset_id'), []);
});
