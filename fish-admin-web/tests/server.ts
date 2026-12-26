import type { Plugin, PreviewServer, ViteDevServer } from "vite";
import sharp from "sharp";
import { createHash } from "node:crypto";
import { roles, type Asset, type Fish } from "../src/model";
const hash = (data: Buffer) => createHash("sha256").update(data).digest("hex");
async function media(data: Buffer, card: boolean) {
  const image = sharp(data, { limitInputPixels: 16000000, failOn: "warning" });
  const { format, pages, autoOrient } = await image.metadata();
  if (!["jpeg", "png", "webp"].includes(format) || (pages || 1) > 1)
    throw Error();
  const thumb = await image
    .rotate()
    .resize(card ? 180 : 240, card ? undefined : 320, {
      fit: "inside",
      withoutEnlargement: true,
    })
    .webp({ quality: 78 })
    .toBuffer();
  return {
    data,
    thumb,
    sha: hash(data),
    size: data.length,
    type: "image/" + format,
    w: autoOrient.width,
    h: autoOrient.height,
  };
}
type Media = Awaited<ReturnType<typeof media>>;
export async function database() {
  const files = new Map<string, Media>();
  const samples: Media[] = [];
  for (let k = 0; k < 12; k++) {
    const data = await sharp("tests/sheet.png")
      .extract({
        left: (k % 4) * 362,
        top: Math.floor(k / 4) * 362,
        width: 362,
        height: 362,
      })
      .png()
      .toBuffer();
    const m = await media(data, k >= 4 && k <= 8);
    samples.push(m);
    files.set(m.sha, m);
  }
  const asset = (
    m: Media,
    id: string,
    i: number,
    v = 1,
    history?: string,
  ): Asset => ({
    role: roles[i],
    url: "/api/lab/media/" + id + "/" + i,
    thumb: "/api/lab/thumb/" + m.sha,
    v,
    sha: m.sha,
    size: m.size,
    w: m.w,
    h: m.h,
    type: m.type,
    time: new Date().toISOString(),
    history,
  });
  const rows: Fish[] =
    "草鱼 鲫鱼 鲤鱼 鲈鱼 鲢鱼 鲶鱼 鳜鱼 青鱼 鳙鱼 罗非鱼 鲮鱼 黑鱼 翘嘴鲌 黄颡鱼 鲳鱼 鳊鱼 鲟鱼 鳗鱼 鲱鱼 鲑鱼"
      .split(" ")
      .map((name, n) => {
        const id = n ? "fish_" + n : "01_grass_carp";
        const assets = roles.map((_, i) =>
          asset(
            samples[
              i > 1 ? i + 2 : i && n === 0 ? 8 : [0, 1, 2, 3, 9, 10, 11][n % 7]
            ],
            id,
            i,
          ),
        );
        if (n % 5 === 1) assets[3].state = "待审核";
        if (n % 5 === 2) assets[5].url = assets[5].thumb = "";
        if (n === 3) assets[4].state = "未发布";
        if (n === 4) assets.push({ ...assets[5], role: "COVER_LIST" });
        if (n === 6) assets[4].state = "加载失败";
        return { id, name, assets };
      });
  const jobs = new Map<
    string,
    { key: string; m: Media; stage: string; result?: Asset }
  >();
  function change(
    action: string,
    f: Fish,
    i: number,
    v: number,
    op: string,
    m?: Media,
  ) {
    const matches = f.assets.filter((a) => a.role === roles[i]);
    if (matches.length !== 1) return;
    const a = matches[0],
      key = [f.id, i, v].join("/");
    const job = jobs.get(op);
    if (job && job.key !== key) return;
    if (action === "status")
      return { stage: job?.stage || "未知", result: job?.result };
    if (job?.result) return job.result;
    if (a.v !== v) return;
    if (action === "upload" && m && !job) {
      jobs.set(op, { key, m, stage: "上传" });
      return { sha: m.sha };
    }
    if (action === "bind" && job?.stage === "上传") {
      job.stage = "绑定";
      return { bound: true };
    }
    const next =
      action === "restore" && a.history
        ? files.get(a.history)
        : action === "publish" && job?.stage === "绑定"
          ? job.m
          : undefined;
    if (!next) return;
    files.set(next.sha, next);
    const result = asset(next, f.id, i, v + 1, a.sha);
    f.assets[f.assets.indexOf(a)] = result;
    jobs.set(op, { key, m: next, stage: "发布", result });
    return result;
  }
  return { rows, files, change };
}
export default {
  name: "isolated-fish",
  apply: "serve",
  async configureServer(
    server: Pick<ViteDevServer | PreviewServer, "middlewares">,
  ) {
    const { rows, files, change } = await database();
    server.middlewares.use("/api/lab", async (req, res) => {
      const fail = (code: number) => {
        res.statusCode = code;
        res.end();
      };
      const json = (value: unknown) => {
        res.setHeader("Content-Type", "application/json");
        res.end(JSON.stringify(value));
      };
      res.setHeader("Cache-Control", "no-store");
      if (
        !/^127\.0\.0\.1:\d+$/.test(req.headers.host || "") ||
        req.socket.remoteAddress !== "127.0.0.1"
      )
        return fail(403);
      const [, action, id, index, version, op] = req
        .url!.split("?")[0]
        .split("/");
      const f = rows.find((x) => x.id === id),
        i = Number(index);
      if (req.method === "GET") {
        if (action === "rights") return json({ review: true, publish: true });
        if (action === "list") return json(rows);
        if (action === "detail" && f) return json(f);
        if (action === "media" || action === "thumb") {
          const t = action === "thumb",
            m = files.get(
              t ? id : f?.assets.find((a) => a.role === roles[i])?.sha || "",
            );
          if (!m) return fail(404);
          res.setHeader("Content-Type", t ? "image/webp" : m.type);
          res.end(t ? m.thumb : m.data);
          return;
        }
        if (action === "status" && f)
          return json(change(action, f, i, +version, op));
        return fail(404);
      }
      if (
        req.method !== "POST" ||
        req.headers.origin !== "http://" + req.headers.host ||
        req.headers["x-lab"] !== "local" ||
        !f ||
        !roles[i] ||
        !op ||
        !["upload", "bind", "publish", "restore"].includes(action)
      )
        return fail(403);
      try {
        let m;
        if (action === "upload") {
          const chunks: Buffer[] = [];
          let size = 0;
          for await (const chunk of req) {
            size += chunk.length;
            if (size > 12582912) return fail(413);
            chunks.push(chunk);
          }
          m = await media(Buffer.concat(chunks), !!i);
          if (m.type !== req.headers["content-type"]) return fail(415);
        }
        const result = change(action, f, i, +version, op, m);
        if (!result) return fail(409);
        json(result);
      } catch {
        fail(422);
      }
    });
  },
} satisfies Plugin;
