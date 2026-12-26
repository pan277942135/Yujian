import { test, expect } from "@playwright/test";
import { preview } from "vite";
import { readFileSync, readdirSync } from "node:fs";
import sharp from "sharp";
import { createServer } from "vite";
test("V11 静态 WebP 进入候选", async ({ page }) => {
  const s = await createServer({
    server: { host: "127.0.0.1", port: 0, hmr: false },
  });
  try {
    await s.listen();
    const addr = s.httpServer!.address();
    if (!addr || typeof addr === "string") throw Error();
    await page.goto(
      "http://127.0.0.1:" + addr.port + "/fish-admin/01_grass_carp/3",
    );
    const buffer = await sharp("tests/sheet.png").resize(256).webp().toBuffer();
    await page
      .locator("input[type=file]")
      .setInputFiles({ name: "still.webp", mimeType: "image/webp", buffer });
    await expect(page.getByRole("status")).toContainText("等待人工");
    await expect(page.locator(".pair")).toContainText("image/webp");
  } finally {
    await s.close();
  }
});
for (const mode of ["dist", ".lab/java-candidate"])
  test("V12 " + mode + " anonymous deep link closed", async ({ page }) => {
    const s = await preview({
      configFile: false,
      base: "/fish-admin/",
      build: { outDir: mode },
      preview: { port: 0, host: "127.0.0.1" },
    });
    try {
      const addr = s.httpServer.address();
      if (!addr || typeof addr === "string") throw Error();
      const calls: string[] = [];
      page.on("request", (r) => {
        if (r.url().includes("/api/")) calls.push(r.url());
      });
      await page.goto("http://127.0.0.1:" + addr.port + "/fish-admin/sample/3");
      await page.reload();
      await expect(page.locator("h1")).toContainText(
        mode === "dist" ? "等待 Java" : "身份服务未配置",
      );
      expect(calls).toEqual([]);
      await expect(page.locator("input")).toHaveCount(0);
      for (const name of readdirSync(mode + "/assets"))
        expect(readFileSync(mode + "/assets/" + name, "utf8")).not.toMatch(
          /\/api\/lab\/|X-Lab|01_grass_carp|127\.0\.0\.1|BEGIN .*PRIVATE KEY|Bearer [A-Za-z0-9]+|AI 样图/,
        );
    } finally {
      await s.close();
    }
  });
