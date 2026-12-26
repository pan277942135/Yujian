import type { Admin } from "./admin";
import { digest } from "./digest";
import { roles } from "./model";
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
export async function verify(f: Fish, i: number, expected: Asset) {
  const row = (await list()).find((x) => x.id === f.id);
  const detail = await request<Fish>("detail/" + f.id);
  const byRole = (assets: Asset[]) =>
    roles.map((role) => {
      const matches = assets.filter((a) => a.role === role);
      if (matches.length !== 1 || assets.length !== roles.length)
        throw Error("角色不唯一或缺失");
      return matches[0];
    });
  if (expected.role !== roles[i]) throw Error("目标角色不匹配");
  const want = byRole(f.assets).map((a) =>
    a.role === expected.role ? expected : a,
  );
  if (
    !row ||
    detail.id !== f.id ||
    [detail, row].some(
      (x) => JSON.stringify(byRole(x.assets)) !== JSON.stringify(want),
    )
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

export const previewAdmin: Admin = {
  environment: "● 隔离预览 · AI 样图",
  list,
  async denial() {
    const rights = await request<{ review: boolean; publish: boolean }>(
      "rights",
    );
    return !rights.review
      ? "缺少审核权限"
      : !rights.publish
        ? "缺少发布权限"
        : "";
  },
  async commit(
    { fish: f, role, before: a, operationId: op, action },
    progress,
  ) {
    const i = roles.indexOf(role);
    if (i < 0 || a.role !== role) throw Error("槽位不匹配");
    const c = action.kind === "publish" ? action : undefined;
    const restore = action.kind === "restore";
    const tail = [f.id, i, a.v, op].join("/");
    const call = <T>(action: string, b = new Blob()) =>
      request<T>(action + "/" + tail, b);
    let stage = "",
      published = false;
    try {
      if (!restore && c) {
        stage = "上传";
        progress(stage);
        if ((await call<{ sha: string }>("upload", c.blob)).sha !== c.sha)
          throw Error("上传摘要不匹配");
        stage = "绑定";
        progress(stage);
        if (!(await call<{ bound: boolean }>("bind")).bound)
          throw Error("未绑定");
      }
      stage = restore ? "恢复" : "发布";
      progress(stage);
      const result = await call<Asset>(restore ? "restore" : "publish");
      published = true;
      stage = "回读";
      progress(stage);
      if (result.sha !== (restore ? a.history : c?.sha) || result.v !== a.v + 1)
        throw Error("版本或内容不符");
      const updated = await verify(f, i, result);
      return { updated, result };
    } catch (e) {
      const status = await request<{ stage: string }>("status/" + tail).catch(
        () => null,
      );
      throw Error(
        (published ? "回读失败，已提交" : stage + "待处理") +
          " · " +
          (status?.stage && status.stage !== "未知"
            ? "服务记录 " + status.stage
            : "结果未知") +
          " · " +
          String(e) +
          " · 操作 " +
          op +
          " ，请刷新核查",
      );
    }
  },
};
