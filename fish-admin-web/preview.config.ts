import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
import lab from "./tests/server";

// Loaded only by the dedicated preview launcher. Never emit into dist.
export default defineConfig({
  base: "/fish-admin/",
  define: { "import.meta.env.FISH_ISOLATED": "true" },
  build: { outDir: ".lab/isolated" },
  plugins: [
    vue(),
    {
      name: "loopback-only",
      async configurePreviewServer(server) {
        server.middlewares.use((req, res, next) => {
          const path = req.url?.split("?")[0] || "";
          if (
            req.socket.remoteAddress !== "127.0.0.1" ||
            req.headers.host !== "127.0.0.1:4177" ||
            (req.headers.origin &&
              req.headers.origin !== "http://127.0.0.1:4177") ||
            (!path.startsWith("/fish-admin/") && !path.startsWith("/api/lab/"))
          ) {
            res.writeHead(403).end();
            return;
          }
          res.setHeader("Cache-Control", "no-store");
          next();
        });
        await lab.configureServer.call(this, server);
      },
    },
  ],
  preview: { host: "127.0.0.1", port: 4177, strictPort: true, cors: false },
});
