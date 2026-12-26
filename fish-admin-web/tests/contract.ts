import test from "node:test";
import assert from "node:assert/strict";
import { database } from "./server";
test("local state machine requires binding and CAS, replay is stable", async () => {
  const { rows, files, change } = await database(),
    f = rows[0],
    old = f.assets[0],
    m = files.get(f.assets[2].sha)!;
  const step = (action: string, id = "a") => change(action, f, 0, 1, id, m);
  assert.equal(step("publish"), undefined);
  for (const id of ["a", "b"]) {
    assert.ok(step("upload", id));
    assert.ok(step("bind", id));
  }
  assert.equal(f.assets[0], old);
  const result = step("publish");
  assert.equal(f.assets[0].sha, m.sha);
  assert.equal(step("publish"), result);
  assert.equal(step("publish", "b"), undefined);
  assert.equal(f.assets[0].v, 2);
});
