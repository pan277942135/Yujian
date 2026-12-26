import type { Fish, Asset } from "./model";
export const locked = "生产只读 · 等待 Java 契约及身份验证，暂未开放访问";
export async function request<T>(
  path: string,
  body?: Blob,
  ms = 8000,
): Promise<T> {
  if (
    !(import.meta.env.FISH_ISOLATED === true && window.isSecureContext) &&
    (!import.meta.env.DEV || location.hostname !== "127.0.0.1")
  )
    throw Error(locked);
  const res = await fetch("/api/lab/" + path, {
    method: body ? "POST" : "GET",
    body,
    headers: { "X-Lab": "local" },
    cache: "no-store",
    signal: AbortSignal.timeout(ms),
  });
  if (!res.ok)
    throw Error(
      (
        {
          401: "会话失效",
          403: "访问拒绝",
          409: "版本冲突，请刷新重新比对",
        } as Record<number, string>
      )[res.status] || "请求失败 " + res.status,
    );
  return res.json();
}
export const list = () => request<Fish[]>("list");
export async function digest(b: Blob) {
  return Array.from(
    new Uint8Array(
      await crypto.subtle.digest("SHA-256", await b.arrayBuffer()),
    ),
    (v) => v.toString(16).padStart(2, "0"),
  ).join("");
}
export async function verify(f: Fish, i: number, expected: Asset) {
  const row = (await list()).find((x) => x.id === f.id);
  const detail = await request<Fish>("detail/" + f.id);
  const want = f.assets.slice();
  want[i] = expected;
  if (
    !row ||
    detail.id !== f.id ||
    [detail, row].some((x) => JSON.stringify(x.assets) !== JSON.stringify(want))
  )
    throw Error("列表或详情不一致");
  for (const a of want) {
    if (!a.url) continue;
    const r = await fetch(a.url, {
      cache: "reload",
      signal: AbortSignal.timeout(8000),
    });
    const b = await r.blob();
    if (
      !r.ok ||
      b.type !== a.type ||
      b.size !== a.size ||
      (await digest(b)) !== a.sha
    )
      throw Error("媒体摘要不一致");
    const img = await createImageBitmap(b);
    const ok = img.width === a.w && img.height === a.h;
    img.close();
    if (!ok) throw Error("分辨率不一致");
  }
  return detail;
}
