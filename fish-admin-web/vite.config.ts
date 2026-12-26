import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
import lab from "./tests/server";
export default defineConfig({
  base: "/fish-admin/",
  define: { "import.meta.env.FISH_ISOLATED": "false" },
  plugins: [vue(), lab],
  server: { host: "127.0.0.1" },
});
