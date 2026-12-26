import { defineConfig } from "@playwright/test";
export default defineConfig({
  workers: 1,
  testDir: "tests",
  testMatch: "*.spec.ts",
  timeout: 35000,
  expect: { timeout: 5500 },
  reporter: "list",
  use: { viewport: { width: 1440, height: 960 }, trace: "off" },
});
