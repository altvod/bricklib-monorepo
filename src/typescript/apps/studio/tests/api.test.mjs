import assert from "node:assert/strict";
import test from "node:test";
import { loadJson, sendJson } from "../src/api.ts";

test("Studio reports HTTP failures in English", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response(null, {status: 503}));
  await assert.rejects(loadJson("/api/project"), /Request failed: 503/);
});

test("Studio sends a JSON operation and reads its ID", async (t) => {
  t.mock.method(globalThis, "fetch", async (url, options) => {
    assert.equal(url, "/api/operations");
    assert.equal(options.method, "POST");
    assert.equal(JSON.parse(options.body).type, "file-export");
    return Response.json({operation_id: "abc"});
  });
  assert.equal((await sendJson("/api/operations", {type:"file-export"})).operation_id, "abc");
});
