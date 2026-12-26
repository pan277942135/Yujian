import test from "node:test";
import assert from "node:assert/strict";
import { JavaReader, publicList, publicDetail, returnPath } from "../src/java";
import { inspect } from "../src/images";
import sharp from "sharp";
const envelope = (data: unknown) => ({ code: "00000", data });
const list = envelope([
  { id: "test", name_cn: "样例", image: "ignore", cover_image: "old" },
]);
const row = publicList(list)[0];
const card = (role: string) => ({
  card_type: role,
  type: role,
  species_id: "test",
  status: "ACTIVE",
  image_url: "http://invalid.example/03_ecology.png",
});
const detail = (...cards: unknown[]) =>
  envelope({ species: { id: "test" }, cards });
test("V01 list ignores image fallback", () => assert.equal(row.cover, "old"));
test("V02 role mapping ignores order and HTTP", () => {
  const d = publicDetail(row, detail(card("ECO"), card("HERO")));
  assert.equal(d.slots[0].state, "缺图");
  assert.equal(d.slots[3].state, "媒体地址未受信");
  assert.equal(d.slots[3].url, "");
  assert.equal(d.slots[1].state, "媒体地址未受信");
});
test("V03 duplicate and unknown", () => {
  const d = publicDetail(
    row,
    detail(card("ECO"), card("ECO"), card("COVER_LIST")),
  );
  assert.equal(d.slots[3].state, "冲突");
  assert.deepEqual(d.unknown, ["COVER_LIST"]);
});
test("V04 reject cross species", () =>
  assert.throws(() =>
    publicDetail(row, detail({ ...card("ECO"), species_id: "other" })),
  ));
test("V05 failed envelope", () =>
  assert.throws(() => publicList({ code: "FAILED", data: [] })));
test("V06 local deep links", () => {
  for (const path of [
    "//other",
    "/fish-admin/../admin",
    "/fish-admin/%2f",
    "/fish-admin/x/6",
  ])
    assert.equal(returnPath(path), "/fish-admin/");
  assert.equal(returnPath("/fish-admin/a/3"), "/fish-admin/a/3");
});
const provider = {
  login: async () => {},
  logout: async () => {},
  session: async () => ({ canRead: true, expiresAt: Date.now() + 10000 }),
};
test("V07 expired or insufficient rights block before request", async () => {
  for (const [canRead, expiresAt, reason] of [
    [true, 0, /过期/],
    [false, Date.now() + 10000, /权限/],
  ] as const)
    await assert.rejects(
      new JavaReader({
        ...provider,
        session: async () => ({ canRead, expiresAt }),
      }).read(),
      reason,
    );
});
for (const status of [401, 403, 503])
  test("V" + status + " map without exposing response body", async (t) => {
    t.mock.method(
      globalThis,
      "fetch",
      async () => new Response("sensitive", { status }),
    );
    await assert.rejects(
      new JavaReader(provider).read(),
      status === 401 ? /过期/ : status === 403 ? /权限/ : /503/,
    );
  });
test("V08 network error", async (t) => {
  t.mock.method(globalThis, "fetch", async () => {
    throw Error("internal");
  });
  await assert.rejects(new JavaReader(provider).read(), /中断/);
});
test("V09 three media formats, pixel cap", async () => {
  for (const kind of ["png", "jpeg", "webp"] as const) {
    const b = await sharp({
      create: { width: 32, height: 40, channels: 3, background: "white" },
    })
      .toFormat(kind)
      .toBuffer();
    inspect(b, "a." + kind, "image/" + kind);
    if (kind === "png") {
      b.writeUInt32BE(4096, 16);
      b.writeUInt32BE(4096, 20);
      assert.throws(() => inspect(b, "a.png", "image/png"), /超限/);
    }
  }
});
test("V10 animated WebP rejected", () => {
  const b = Buffer.alloc(30);
  b.write("RIFF");
  b.write("WEBPVP8X", 8);
  b.writeUInt32LE(10, 16);
  b[20] = 2;
  assert.throws(() => inspect(b, "x.webp", "image/webp"), /动画/);
});
