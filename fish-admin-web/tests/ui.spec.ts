import { test, expect, type Page } from "@playwright/test";
import { createServer, type ViteDevServer } from "vite";
import sharp from "sharp";
import { mkdirSync, readFileSync, readdirSync } from "node:fs";
import { createHash } from "node:crypto";
import type { Fish } from "../src/model";
let server: ViteDevServer, base: string;
const out = ".lab/evidence/",
  grass = "01_grass_carp",
  slot = grass + "/0";
mkdirSync(out, { recursive: true });
test.beforeAll(async () => {
  server = await createServer({
    server: { port: 0, host: "127.0.0.1", hmr: false },
  });
  await server.listen();
  const addr = server.httpServer!.address();
  if (!addr || typeof addr === "string") throw Error();
  base = "http://127.0.0.1:" + addr.port;
});
test.afterAll(async () => {
  await server?.close();
});
const errors: string[] = [];
test.beforeEach(async ({ page: p }) => {
  errors.length = 0;
  p.on("pageerror", (e) => errors.push(String(e)));
  p.on("dialog", (d) => d.accept());
  await p.route("**/*", (r) =>
    r
      .request()
      .url()
      .startsWith(base + "/")
      ? r.continue()
      : r.abort(),
  );
});
test.afterEach(() => expect(errors).toEqual([]));
async function open(p: Page, path = "") {
  await p.goto(base + "/fish-admin/" + path);
  await expect(p.locator("h1")).toBeVisible();
}
const shot = async (p: Page, name: string) => {
  await p.evaluate(() => window.scrollTo(0, 0));
  await p.waitForTimeout(500);
  await p.screenshot({
    path: out + name + ".png",
    fullPage: !name.startsWith("overview-"),
  });
};
const status = (p: Page) => p.getByRole("status");
const file = async (w = 300, h = 190) => ({
  name: "sample.png",
  mimeType: "image/png",
  buffer: await sharp("tests/sheet.png")
    .extract({ left: 0, top: 724, width: 362, height: 362 })
    .resize(w, h, { fit: "fill" })
    .ensureAlpha(0.5)
    .png()
    .toBuffer(),
});
const input = (p: Page) => p.locator("input[type=file]");
async function prepare(p: Page, path = slot) {
  await open(p, path);
  await input(p).setInputFiles(await file());
  await expect(status(p)).toContainText("等待人工");
  await p.getByText("鱼种与清晰度已核对").click();
  await p.getByText("知识内容已核对").click();
}
const publish = (p: Page) => p.getByText("上传并发布").click();
async function snapshot(p: Page) {
  const all: Fish[] = await (
    await p.request.get(base + "/api/lab/list")
  ).json();
  const f: Fish = await (
    await p.request.get(base + "/api/lab/detail/" + grass)
  ).json();
  expect(all[0]).toEqual(f);
  for (const a of f.assets) {
    const r = await p.request.get(base + a.url),
      buf = await r.body(),
      meta = await sharp(buf).metadata();
    expect([
      createHash("sha256").update(buf).digest("hex"),
      buf.length,
      meta.width,
      meta.height,
      r.headers()["content-type"],
    ]).toEqual([a.sha, a.size, a.w, a.h, a.type]);
  }
  return f.assets;
}
for (const i of [0, 3])
  test(i ? "T08 ecology only" : "T07 cover only", async ({ page: p }) => {
    if (!i)
      await p.context().tracing.start({ screenshots: true, snapshots: true });
    const before = await snapshot(p);
    await prepare(p, grass + "/" + i);
    if (i) {
      const buffer = await sharp("tests/sheet.png")
        .extract({ left: 362, top: 362, width: 362, height: 362 })
        .resize(320)
        .png()
        .toBuffer();
      await input(p).setInputFiles({
        name: "eco.png",
        mimeType: "image/png",
        buffer,
      });
      await expect(status(p)).toContainText("等待人工");
      for (const s of ["鱼种与清晰度", "知识内容"])
        await p.getByText(s).click();
    }
    if (!i) await shot(p, "compare");
    await publish(p);
    await expect(status(p)).toContainText("回读一致");
    const after = await snapshot(p);
    expect(after[i].sha).not.toBe(before[i].sha);
    expect(after[i].v).toBe(before[i].v + 1);
    expect(after.filter((_, j) => i !== j)).toEqual(
      before.filter((_, j) => i !== j),
    );
    console.log(JSON.stringify({ before: before[i], after: after[i] }));
    if (!i) {
      await shot(p, "verified");
      await p.context().tracing.stop({ path: out + "flow.zip" });
    }
  });
test("T09 card sequence", async ({ page: p }) => {
  await open(p, grass);
  await shot(p, "workbench");
  for (let i = 1; i <= 5; i++) {
    await p
      .getByRole("button", { name: new RegExp("^0" + i) })
      .first()
      .click();
    await expect(p.locator(".preview img")).toHaveAttribute(
      "src",
      new RegExp("/" + i + "$"),
    );
  }
});
test("T10 drop", async ({ page: p }) => {
  await open(p, slot);
  const dataTransfer = await p.evaluateHandle(
    (bytes) => {
      const d = new DataTransfer();
      d.items.add(
        new File([new Uint8Array(bytes)], "d.png", { type: "image/png" }),
      );
      return d;
    },
    [...(await file(40, 50)).buffer],
  );
  await p.locator(".drop").dispatchEvent("drop", { dataTransfer });
  await expect(status(p)).toContainText("等待人工");
});
test("T11 cancel reselect", async ({ page: p }) => {
  await prepare(p);
  await p.getByText("取消候选").click();
  await expect(p.locator(".preview img")).toHaveCount(1);
  await input(p).setInputFiles(await file());
  await expect(p.locator(".preview img")).toHaveCount(2);
});
test("T12 transparent portrait optimized", async ({ page: p }) => {
  await open(p, grass + "/2");
  await p.getByText("本地优化").click();
  await input(p).setInputFiles(await file(350, 500));
  await expect(p.locator(".pair")).toContainText("350 × 500");
  const candidate = await p
    .locator(".preview img")
    .last()
    .evaluate(async (el) =>
      Array.from(
        new Uint8Array(
          await (await fetch((el as HTMLImageElement).src)).arrayBuffer(),
        ),
      ),
    );
  expect(
    (await sharp(Buffer.from(candidate)).metadata()).hasAlpha,
  ).toBeTruthy();
  for (const label of ["鱼种与清晰度", "知识内容"])
    await p.getByText(label).click();
  await publish(p);
  await expect(status(p)).toContainText("回读一致");
  expect((await snapshot(p))[2].sha).toBe(
    createHash("sha256").update(Buffer.from(candidate)).digest("hex"),
  );
});
for (const n of [13, 14, 15])
  test("T" + n + " invalid file", async ({ page: p }) => {
    let writes = 0;
    p.on("request", (r) => {
      if (r.method() === "POST") writes++;
    });
    await open(p, slot);
    const f = await file();
    if (n === 13) f.name = "bad.jpg";
    if (n === 14) f.buffer = f.buffer.subarray(0, 36);
    if (n === 15) f.buffer = Buffer.alloc(12582913);
    await input(p).setInputFiles(f);
    await expect(status(p)).toContainText("校验失败");
    if (n === 14) await shot(p, "error");
    await input(p).setInputFiles(await file());
    await expect(status(p)).toContainText("等待人工");
    expect(writes).toBe(0);
  });
test("T16 unauthorized", async ({ page: p }) => {
  for (const code of [401, 403]) {
    await p.route("**/lab/list", (r) =>
      r.fulfill({ status: code, body: "private-marker" }),
    );
    await open(p);
    await expect(p.locator("h1")).toContainText(
      code === 401 ? "会话失效" : "访问拒绝",
    );
    await expect(p.locator("body")).not.toContainText("private-marker");
  }
});
test("T17 expired on write", async ({ page: p }) => {
  await prepare(p);
  await p.route("**/upload/**", (r) => r.fulfill({ status: 401 }));
  await publish(p);
  await expect(status(p)).toContainText("会话失效");
  await expect(input(p)).toBeDisabled();
});
test("T18 missing grants", async ({ page: p }) => {
  for (const review of [false, true]) {
    await p.route("**/lab/rights", (r) =>
      r.fulfill({ json: { review, publish: !review } }),
    );
    await open(p, slot);
    await expect(p.locator("main")).toContainText(
      review ? "缺少发布" : "缺少审核",
    );
    await expect(input(p)).toHaveCount(0);
  }
});
test("T19 offline retry", async ({ page: p }) => {
  await p.route("**/lab/list", (r) => r.abort(), { times: 1 });
  await open(p);
  await expect(p.locator("h1")).toContainText("fetch");
  await p.route("**/lab/list", async (r) => {
    await new Promise((resolve) => setTimeout(resolve, 400));
    await r.continue();
  });
  await p.getByText("重试").click();
  await expect(p.locator("tbody tr")).toHaveCount(20);
});
test("T20 late media and switch", async ({ page: p }) => {
  await p.route("**/media/01_grass_carp/*", async (r) => {
    await new Promise((resolve) => setTimeout(resolve, 450));
    await r.continue();
  });
  await open(p, slot);
  await input(p).setInputFiles(await file());
  await p.getByLabel("鱼种", { exact: true }).selectOption("fish_1");
  await p.waitForTimeout(550);
  await expect(p.locator(".desk img").first()).toHaveAttribute("src", /fish_1/);
  await expect(p.locator('[src^="blob:"]')).toHaveCount(0);
});
test("T21 double click", async ({ page: p }) => {
  let count = 0;
  p.on("request", (r) => {
    if (r.url().includes("/upload/")) count++;
  });
  await prepare(p, grass + "/4");
  await p.getByText("上传并发布").evaluate((el) => {
    (el as HTMLElement).click();
    (el as HTMLElement).click();
  });
  await expect(status(p)).toContainText("回读一致");
  expect(count).toBe(1);
});
for (const [n, action, message] of [
  [22, "upload", "版本冲突"],
  [23, "upload", "结果未知"],
  [24, "bind", "绑定待处理"],
  [25, "detail", "回读失败"],
  [26, "media", "媒体摘要不一致"],
] as const)
  test("T" + n + " " + message, async ({ page: p }) => {
    await prepare(p, grass + "/" + (n === 25 ? 1 : n === 26 ? 2 : 5));
    const prev = await snapshot(p);
    if (n === 22) {
      const second = await p.context().newPage();
      second.on("dialog", (d) => d.accept());
      await prepare(second, grass + "/5");
      await publish(second);
      await expect(status(second)).toContainText("回读一致");
      await second.close();
    }
    const oldBytes =
      n === 26
        ? await (await p.request.get(base + prev[2].url)).body()
        : Buffer.alloc(0);
    let uploads = 0;
    p.on("request", (r) => {
      if (r.url().includes("/upload/")) uploads++;
    });
    if (n !== 22)
      await p.route("**/lab/" + action + "/**", async (r) => {
        if (n === 23) await new Promise((resolve) => setTimeout(resolve, 8700));
        if (n === 26)
          return r.fulfill({ contentType: "image/png", body: oldBytes });
        await r.fulfill({ status: 500 });
      });
    await publish(p);
    await expect(status(p)).toContainText(message, { timeout: 12000 });
    expect(uploads).toBe(1);
    await expect(status(p)).not.toContainText("完成");
  });
test("T27 restore", async ({ page: p }) => {
  const before = await snapshot(p);
  await prepare(p, grass + "/3");
  await p.getByText("取消候选").click();
  if (!before[3].history) {
    await input(p).setInputFiles(await file());
    for (const s of ["鱼种与清晰度", "知识内容"]) await p.getByText(s).click();
    await publish(p);
    await expect(status(p)).toContainText("回读一致");
  }
  const changed = await snapshot(p);
  await p.getByText("恢复上一版本").click();
  await expect(status(p)).toContainText("回读一致 v" + (changed[3].v + 1));
  expect((await snapshot(p))[3].sha).toBe(changed[3].history);
});
test("T28 deep refresh", async ({ page: p }) => {
  await open(p, slot);
  await p.reload();
  await expect(input(p)).toBeVisible();
});
test("T29 preserve filter focus", async ({ page: p }) => {
  await open(p);
  await p.getByLabel("搜索").fill("草");
  await p.locator("#fish" + grass).click();
  await p.getByText("返回总览").click();
  await expect(p.getByLabel("搜索")).toHaveValue("草");
  await expect(p.locator("#fish" + grass)).toBeFocused();
});
test("T30 viewports keyboard", async ({ page: p }) => {
  for (const width of [1440, 1280, 1920, 1024, 390]) {
    await p.setViewportSize({ width, height: width === 390 ? 844 : 960 });
    await open(p);
    await expect(p.locator(".thumb img").first()).toBeVisible();
    await p.keyboard.press("Tab");
    expect(
      await p.evaluate(() => document.activeElement !== document.body),
    ).toBeTruthy();
    expect(
      await p.evaluate(() => document.body.scrollWidth),
    ).toBeLessThanOrEqual(width);
    await expect
      .poll(() =>
        p
          .locator(".thumb img")
          .evaluateAll(
            (es) =>
              es.filter((e) => (e as HTMLImageElement).naturalWidth > 0).length,
          ),
      )
      .toBeGreaterThanOrEqual(width === 390 ? 2 : 12);
    await shot(p, "overview-" + width);
    const rect = await p.locator(".thumb").first().boundingBox();
    if (!rect) throw Error("missing preview");
    const pixels = await sharp(out + "overview-" + width + ".png")
      .extract({
        top: Math.round(rect.y) + 6,
        left: Math.round(rect.x) + 6,
        width: 60,
        height: 48,
      })
      .png()
      .toBuffer();
    const stats = await sharp(pixels).stats();
    expect(stats.channels[0].stdev).toBeGreaterThan(10);
    await p.locator("#fish" + grass).press("Enter");
    await expect(p.locator(".desk")).toBeVisible();
    expect(
      await p.evaluate(() => document.body.scrollWidth),
    ).toBeLessThanOrEqual(width);
  }
});
test("T31 dist scan", () => {
  for (const f of readdirSync("dist/assets"))
    expect(readFileSync("dist/assets/" + f, "utf8")).not.toMatch(
      /api\/lab|01_grass_carp|tests\/sheet|BEGIN .*PRIVATE KEY|Bearer [a-zA-Z0-9]+|127\.0\.0\.1|AI 样图/,
    );
});
test("T32 reject cross origin", async ({ page: p }) => {
  expect(
    (
      await p.request.post(base + "/api/lab/upload/" + grass + "/0/1/test", {
        headers: { Origin: "https://invalid.example", "X-Lab": "local" },
      })
    ).status(),
  ).toBe(403);
});
test("T33 resources errors", async ({ page: p }) => {
  const log: string[] = [];
  p.on("console", (m) => {
    if (m.type() === "error") log.push(m.text());
  });
  await open(p);
  await expect(p.locator(".thumb img").first()).toBeVisible();
  await p.waitForTimeout(600);
  const stats = await p.evaluate(() => {
    const entries = performance.getEntriesByType(
      "resource",
    ) as PerformanceResourceTiming[];
    return {
      requests: entries.length,
      transfer: entries.reduce((n, e) => n + e.transferSize, 0),
      thumbBytes: entries
        .filter((e) => e.name.includes("/thumb/"))
        .reduce((a, e) => a + e.encodedBodySize, 0),
      thumbs: entries.filter((e) => e.name.includes("/thumb/")).length,
      originals: entries.filter((e) => e.name.includes("/media/")).length,
    };
  });
  console.log(stats);
  expect(stats.originals).toBe(0);
  expect(stats.thumbs).toBeLessThanOrEqual(12);
  await open(p, "missing");
  await expect(p.locator("h1")).toContainText("未找到");
  expect(log).toEqual([]);
});
