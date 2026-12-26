import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
export default defineConfig({
  base: "/fish-admin/",
  build: { outDir: ".lab/java-candidate" },
  plugins: [
    vue(),
    {
      name: "java-entry",
      transformIndexHtml: {
        order: "pre",
        handler(html) {
          return html.replace("/src/main.ts", "/src/java-entry.ts");
        },
      },
    },
  ],
});
