import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { mediaPath } from "../src/media";
import {
  JavaAdmin,
  requireGrant,
  type JavaBindings,
  type Principal,
} from "../src/java-admin";
import { roles } from "../src/model";
import { digest } from "../src/digest";
import type { Change } from "../src/admin";
const legacy = "http://81.71.1.11:9001/fish-public/x/03_ecology.png";
const dest = "/fish-admin/published/" + "a".repeat(64);
const allowed = new Map([[legacy, dest]]);
test("R201 exact public media allowlist", () => {
  assert.equal(mediaPath(legacy, "x", allowed), dest);
  assert.equal(mediaPath(legacy, "y", allowed), "");
  assert.equal(mediaPath(legacy, "x"), "");
  for (const value of [
    legacy + "?v=1",
    legacy + "/../private",
    legacy.replace("9001", "9000"),
    "//other.example/x",
  ])
    assert.equal(mediaPath(value, "x", new Map([[value, dest]])), "");
});
test("R202 editor has no transport", () => {
  assert.doesNotMatch(
    readFileSync("src/Editor.vue", "utf8"),
    /\.\/api|\/lab\/|\bfetch\(|X-Lab|隔离库/,
  );
});
const p: Principal = {
  subject: "alice",
  expiresAt: Date.now() + 60000,
  canRead: true,
  permissions: ["read", "review", "upload", "publish", "restore"],
};
test("R203 independent grants", () => {
  for (const permissions of [
    ["read"],
    ["read", "upload"],
    ["read", "review"],
  ] as const)
    assert.throws(
      () => requireGrant({ ...p, permissions: [...permissions] }, ["publish"]),
      /权限/,
    );
  assert.throws(() => requireGrant({ ...p, expiresAt: 0 }, ["read"]), /过期/);
  assert.throws(() => requireGrant(p, ["accounts"]), /权限/);
});
const blob = new Blob(["sample"]);
const assets = roles.map((role) => ({
  role,
  v: 2,
  sha: "0".repeat(64),
  size: 1,
  type: "image/png",
  w: 1,
  h: 1,
  time: "",
  url: "/api/v1/fish/knowledge-media/x/a/b",
}));
const fish = { id: "x", name: "test", assets };
const change: Change = {
  action: {
    kind: "publish",
    sha: await digest(blob),
    originalSha: await digest(blob),
    blob,
    visual: true,
    content: true,
  },
  role: "ECO",
  operationId: "unit",
  before: assets[3],
  fish,
};
function fixture() {
  const calls: string[] = [];
  const b: JavaBindings = {
    identity: {
      login: async () => {},
      logout: async () => {},
      session: async () => p,
    },
    list: async () => [fish],
    upload: async () => {
      calls.push("upload");
      return { candidate: "c", sha: await digest(blob) };
    },
    review: async () => {
      calls.push("review");
    },
    publish: async () => {
      calls.push("publish");
      throw Error("timeout");
    },
    restore: async () => {
      throw Error("unexpected");
    },
    readback: async () => fish,
    status: async () => {
      calls.push("status");
      return "待确认";
    },
  };
  return { b, calls, admin: new JavaAdmin(b, "alice") };
}
test("R204 timeout queries status exactly once", async () => {
  const { admin, calls } = fixture();
  await assert.rejects(
    admin.commit(change, () => {}),
    /待确认/,
  );
  assert.deepEqual(calls, ["upload", "review", "publish", "status"]);
});
test("R205 concurrent operation blocked", async () => {
  const { admin } = fixture();
  const first = assert.rejects(admin.commit(change, () => {}));
  await assert.rejects(
    admin.commit(change, () => {}),
    /正在提交/,
  );
  await first;
});
test("R206 identity change and stale roles block upload", async () => {
  const { admin, calls, b } = fixture();
  b.identity.session = async () => ({ ...p, subject: "bob" });
  await assert.rejects(
    admin.commit(change, () => {}),
    /账号/,
  );
  b.identity.session = async () => ({ ...p, permissions: ["read"] });
  await assert.rejects(
    admin.commit(change, () => {}),
    /权限/,
  );
  assert.deepEqual(calls, []);
});
test("R207 unknown or duplicate slots block write", async () => {
  const { admin, calls } = fixture();
  await assert.rejects(
    admin.commit(
      { ...change, fish: { ...fish, assets: [...assets, assets[1]] } },
      () => {},
    ),
    /冲突/,
  );
  assert.deepEqual(calls, []);
});
test("R208 review failure stops publish", async () => {
  const { admin, calls, b } = fixture();
  b.review = async () => {
    throw Error("denied");
  };
  await assert.rejects(admin.commit(change, () => {}));
  assert.deepEqual(calls, ["upload", "status"]);
});
