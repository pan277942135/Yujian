import { chromium } from "playwright";
import { expect } from "@playwright/test";
import sharp from "sharp";
import { createHash } from "node:crypto";
const base = "http://localhost:18081",
  out = ".lab/v11/";
const browser = await chromium.launch();
try {
  const p = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  const errors = [];
  p.setDefaultTimeout(9000);
  p.on("pageerror", (e) => errors.push(String(e)));
  p.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  p.on("dialog", (d) => d.accept());
  const get = async (path) => {
    const r = await p.request.get(base + path);
    expect(r.ok()).toBeTruthy();
    return r;
  };
  const state = async () => {
    const row = (await (await get("/api/lab/list")).json())[0];
    expect(row.name).toBe("草鱼");
    const data = await (await get("/api/lab/detail/" + row.id)).json();
    expect(data).toEqual(row);
    for (const a of row.assets)
      expect(
        createHash("sha256")
          .update(await (await get(a.url)).body())
          .digest("hex"),
      ).toEqual(a.sha);
    return row.assets.map((a) => a.sha);
  };
  const shot = async (name) =>
    p.screenshot({ path: out + name + ".png", fullPage: true });
  await p.goto(base + "/fish-admin/");
  await expect(p.locator("tbody tr")).toHaveCount(20);
  await expect(p.locator("header")).toContainText("隔离预览");
  await expect(p.locator("body")).not.toContainText("生产只读");
  await expect(p.locator(".thumb img").first()).toBeVisible();
  await p.waitForTimeout(500);
  await shot("overview");
  console.log("PASS overview 20 / isolated / no lock");
  await p.locator("#fish01_grass_carp").click();
  await expect
    .poll(() =>
      p
        .locator(".desk img")
        .evaluateAll((items) => items.filter((i) => i.naturalWidth > 0).length),
    )
    .toEqual(6);
  await shot("six");
  console.log("PASS grass carp 6 images");
  const before = await state();
  await p.locator(".desk button").first().click();
  await p.reload();
  await expect(p.locator(".preview img")).toBeVisible();
  const buffer = await sharp("tests/sheet.png")
    .extract({ left: 0, top: 724, width: 362, height: 362 })
    .resize(320)
    .png()
    .toBuffer();
  await p
    .locator("input[type=file]")
    .setInputFiles({ name: "preview.png", mimeType: "image/png", buffer });
  await expect(p.locator(".preview img")).toHaveCount(2);
  await shot("compare");
  for (const label of ["鱼种与清晰度", "知识内容"])
    await p.getByText(label).click();
  await p.getByText("上传并发布").click();
  await expect(p.getByRole("status")).toContainText("回读一致");
  await shot("publish");
  const changed = await state();
  expect(changed[0]).toEqual(createHash("sha256").update(buffer).digest("hex"));
  expect(changed[0]).not.toBe(before[0]);
  expect(changed.slice(1)).toEqual(before.slice(1));
  console.log(
    "PASS upload / compare / publish / readback",
    before[0],
    changed[0],
  );
  await p.reload();
  await p.getByText("恢复上一版本").click();
  await expect(p.getByRole("status")).toContainText("回读一致");
  expect(await state()).toEqual(before);
  await shot("restore");
  expect(errors).toEqual([]);
  console.log("PASS restore / deep refresh / no browser errors");
  const r = await p.request.post(
    base + "/api/lab/upload/01_grass_carp/0/1/no",
    { headers: { Origin: "https://other.example", "X-Lab": "local" } },
  );
  expect(r.status()).toBe(403);
  expect((await p.request.get(base + "/@vite/client")).status()).toBe(404);
  console.log("PASS foreign origin 403 / Vite paths 404");
} finally {
  await browser.close();
}
