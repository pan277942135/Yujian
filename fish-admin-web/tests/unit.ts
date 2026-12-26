import test from "node:test";
import assert from "node:assert/strict";
import { catalog, project, roles, type Asset } from "../src/model";
import { inspect } from "../src/images";
const fish = (n: number) => ({
  id: String(n),
  name: "草鱼",
  assets: roles.map((role) => ({ role, url: role }) as Asset),
});
test("T01 empty", () =>
  assert.deepEqual(catalog([]), { all: [], total: 0, rows: [], size: 0 }));
test("T02 twenty", () =>
  assert.equal(
    catalog(Array.from({ length: 20 }, (_, i) => fish(i))).total,
    120,
  ));
test("T03 paging unique filter", () => {
  const rows = [fish(10), fish(2), fish(3), fish(3)];
  rows[0].assets.pop();
  assert.equal(catalog(rows).total, 18);
  assert.deepEqual(
    catalog(rows, "", "全部", 2, 2).rows.map((f) => f.id),
    ["10"],
  );
  assert.equal(catalog(rows, "草", "缺图").size, 1);
});
test("T04 no fallback", () => {
  const f = fish(1);
  f.assets.shift();
  assert.equal(project(f).slots[0].state, "缺图");
  assert.equal(project(f).slots[1].a?.url, "HERO");
});
test("T05 ecology", () =>
  assert.equal(
    project(fish(1)).slots[Number("03_ecology.png".slice(0, 2))].a?.role,
    "ECO",
  ));
test("T06 conflict and unknown", () => {
  const f = fish(1);
  f.assets.push(f.assets[1], { role: "COVER_LIST" } as Asset);
  assert.equal(project(f).conflicts.length, 3);
  assert.equal(project(f).slots[1].a, undefined);
});
test("animation and SVG", () => {
  const png = Buffer.alloc(40);
  png.write("\x89PNG\r\n\x1a\n", "latin1");
  png.write("acTL", 12);
  assert.throws(() => inspect(png, "a.png", "image/png"), /动画/);
  assert.throws(() => inspect(Buffer.from("<svg/>"), "a.svg", "image/svg+xml"));
});
