// One foreground process per authenticated SSH session. The Cloud Shell URL
// comes from that session, never from X-Forwarded-Host or client input.
import { createServer, request } from "node:http";
const host = process.argv[2] || "";
const test = host === "localhost:18081";
if (!test && !/^8081-[a-z0-9][a-z0-9.-]{1,200}$/.test(host))
  throw Error("Invalid Cloud Shell WEB_HOST");
const origin = (test ? "http://" : "https://") + host;
const target = "127.0.0.1:4177";
const port = test ? 14178 : 4178;
const accepted = new Set([
  host,
  host + ":443",
  ...(!test ? ["localhost:8081", "127.0.0.1:8081"] : []),
]);
const server = createServer((req, res) => {
  const path = req.url?.split("?")[0] || "";
  const deny = (code = 403) => {
    res
      .writeHead(code, { "Cache-Control": "no-store" })
      .end("Preview request refused");
  };
  const post = req.method === "POST";
  if (
    req.socket.remoteAddress !== "127.0.0.1" ||
    !accepted.has(req.headers.host) ||
    (req.headers.origin !== undefined && req.headers.origin !== origin) ||
    (req.headers["sec-fetch-site"] === "cross-site" &&
      req.headers["sec-fetch-mode"] !== "navigate")
  )
    return deny();
  if (path === "/" || path === "/fish-admin") {
    res.writeHead(302, { Location: "/fish-admin/" }).end();
    return;
  }
  if (
    !/^\/(fish-admin\/|api\/lab\/)[a-zA-Z0-9_./-]*$/.test(path) ||
    path.includes("..") ||
    path.includes("//")
  )
    return deny(404);
  if (post) {
    if (
      req.headers.origin !== origin ||
      req.headers["x-lab"] !== "local" ||
      !/^\/api\/lab\/(upload|bind|publish|restore)\//.test(path)
    )
      return deny();
  } else if (req.method !== "GET" && req.method !== "HEAD") return deny(405);
  const headers = { host: target, accept: req.headers.accept || "*/*" };
  if (post) {
    const size = Number(req.headers["content-length"]);
    if (size > 12582912) return deny(413);
    headers.origin = "http://" + target;
    headers["x-lab"] = "local";
    headers["content-type"] =
      req.headers["content-type"] || "application/octet-stream";
  }
  const upstream = request(
    {
      hostname: "127.0.0.1",
      port: 4177,
      path,
      method: req.method,
      headers,
      timeout: 30000,
    },
    (response) => {
      const type =
        response.headers["content-type"] || "application/octet-stream";
      res.writeHead(response.statusCode, {
        "Content-Type": type,
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy":
          "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; form-action 'none'",
        "Referrer-Policy": "no-referrer",
      });
      response.pipe(res);
    },
  );
  upstream.on("error", () => {
    if (!res.headersSent) deny(502);
    else res.destroy();
  });
  upstream.on("timeout", () => upstream.destroy());
  req.on("aborted", () => upstream.destroy());
  req.pipe(upstream);
});
server.listen(port, "127.0.0.1", async () => {
  try {
    const list = await (
      await fetch("http://" + target + "/api/lab/list")
    ).json();
    if (list.length !== 20) throw Error("Unexpected data");
    console.log(
      "鱼鉴隔离预览已就绪，点击下方链接。保留此终端，Ctrl+C 结束转发。\n" +
        origin +
        "/fish-admin/",
    );
  } catch {
    console.error("Preview unavailable. Run preview/service.sh start");
    process.exit(1);
  }
});
process.on("SIGHUP", () => process.exit(0));
