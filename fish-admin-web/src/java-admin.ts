import type { Admin, Change } from "./admin";
import type { Fish, Asset } from "./model";
import { roles } from "./model";
import { digest } from "./digest";
import type { IdentityProvider } from "./java";

export type Permission =
  "read" | "upload" | "review" | "publish" | "restore" | "accounts";
export type Principal = {
  subject: string;
  expiresAt: number;
  canRead: boolean;
  permissions: Permission[];
};
export interface AdminIdentity extends IdentityProvider {
  session(): Promise<Principal>;
}
export function requireGrant(p: Principal, permissions: Permission[]) {
  if (!p.subject || !Number.isFinite(p.expiresAt) || Date.now() >= p.expiresAt)
    throw Error("会话已过期");
  if (
    p.canRead !== true ||
    !Array.isArray(p.permissions) ||
    permissions.some((x) => !p.permissions.includes(x))
  )
    throw Error("无操作权限");
}
// Bind these functions only to reviewed Java operations. The contract must
// supply immutable candidates, server-side review, CAS and operation lookup.
export type JavaBindings = {
  identity: AdminIdentity;
  list(): Promise<Fish[]>;
  upload(c: Change): Promise<{ candidate: string; sha: string }>;
  review(c: Change, candidate: string): Promise<void>;
  publish(c: Change, candidate: string): Promise<Asset>;
  restore(c: Change): Promise<Asset>;
  status(operationId: string): Promise<"未提交" | "已提交" | "失败" | "待确认">;
  readback(id: string): Promise<Fish>;
};
export function checkSlots(f: Fish) {
  if (
    f.assets.length !== roles.length ||
    roles.some((r) => f.assets.filter((a) => a.role === r).length !== 1)
  )
    throw Error("六槽角色缺失或冲突");
}
function checkMediaPath(path: string) {
  if (
    !/^\/fish-admin\/published\/[a-f0-9]{64}$/.test(path) &&
    !/^\/api\/v1\/fish\/knowledge-media\/[a-zA-Z0-9_/-]+(?:\.(?:png|webp|jpe?g))?$/.test(
      path,
    )
  )
    throw Error("媒体地址未受信");
}
export async function verifyPublic(c: Change, result: Asset, after: Fish) {
  checkSlots(c.fish);
  checkSlots(after);
  const expected =
    c.action.kind === "restore" ? c.before.history : c.action.sha;
  if (
    !expected ||
    result.role !== c.role ||
    result.sha !== expected ||
    result.v === c.before.v ||
    c.fish.id !== after.id
  )
    throw Error("版本或内容不符");
  for (const item of after.assets) {
    const baseline =
      item.role === c.role
        ? result
        : c.fish.assets.find((a) => a.role === item.role)!;
    for (const field of ["sha", "v", "w", "h", "size", "type"] as const)
      if (item[field] !== baseline[field]) throw Error("六槽回读不一致");
    checkMediaPath(item.url);
    const res = await fetch(item.url, {
      cache: "reload",
      credentials: "omit",
      mode: "same-origin",
      redirect: "error",
      signal: AbortSignal.timeout(10000),
    });
    if (!res.ok) throw Error("公开媒体不可用");
    const b = await res.blob();
    if (
      b.type !== item.type ||
      b.size !== item.size ||
      (await digest(b)) !== item.sha
    )
      throw Error("媒体摘要不一致");
    const image = await createImageBitmap(b);
    try {
      if (image.width !== item.w || image.height !== item.h)
        throw Error("媒体尺寸不一致");
    } finally {
      image.close();
    }
  }
}
export class JavaAdmin implements Admin {
  environment = "正式环境 · 单槽变更";
  private pending = new Set<string>();
  constructor(
    private bindings: JavaBindings,
    private subject: string,
  ) {}
  private async authorize(...permissions: Permission[]) {
    const p = await this.bindings.identity.session();
    requireGrant(p, ["read", ...permissions]);
    if (p.subject !== this.subject) throw Error("账号已变更，请重新核对");
    return p;
  }
  async denial() {
    const p = await this.authorize();
    return p.permissions.includes("upload") || p.permissions.includes("restore")
      ? ""
      : "仅有读取权限";
  }
  async list() {
    await this.authorize();
    const rows = await this.bindings.list();
    for (const row of rows) {
      if (!/^[a-zA-Z0-9_-]+$/.test(row.id)) throw Error("鱼种标识无效");
      for (const a of row.assets) {
        if (a.url) checkMediaPath(a.url);
        if (a.thumb) checkMediaPath(a.thumb);
      }
    }
    return rows;
  }
  async commit(c: Change, progress: (value: string) => void) {
    const id = c.fish.id;
    if (this.pending.has(id)) throw Error("该鱼种正在提交");
    checkSlots(c.fish);
    const old = c.fish.assets.find((a) => a.role === c.role);
    if (
      !old ||
      old.sha !== c.before.sha ||
      old.v !== c.before.v ||
      old.role !== c.before.role ||
      !old.url ||
      !Number.isSafeInteger(old.v) ||
      !/^([0-9a-f]{64})$/.test(old.sha)
    )
      throw Error("请重新核对基线");
    if (old.state && !["已发布", "体积超标"].includes(old.state))
      throw Error("状态待核实，禁止发布");
    this.pending.add(id);
    const b = this.bindings;
    let sent = false,
      submitted = false;
    try {
      let result: Asset;
      if (c.action.kind === "publish") {
        const a = c.action;
        if (!a.visual || !a.content || (await digest(a.blob)) !== a.sha)
          throw Error("审核或摘要无效");
        await this.authorize("upload", "review", "publish");
        progress("上传候选");
        sent = true;
        const upload = await b.upload(c);
        if (!upload.candidate || upload.sha !== a.sha)
          throw Error("上传摘要不一致");
        await this.authorize("review");
        progress("提交审核");
        await b.review(c, upload.candidate);
        await this.authorize("publish");
        progress("提交发布");
        result = await b.publish(c, upload.candidate);
      } else {
        if (!old.history || old.history !== c.before.history)
          throw Error("无可恢复历史");
        await this.authorize("restore");
        progress("提交恢复");
        sent = true;
        result = await b.restore(c);
      }
      submitted = true;
      progress("独立回读");
      const updated = await b.readback(id);
      await verifyPublic(c, result, updated);
      return { updated, result };
    } catch (error) {
      if (!sent) throw error;
      let status = "待确认";
      try {
        await this.authorize();
        status = await b.status(c.operationId);
      } catch {
        /* Keep an indeterminate result. */
      }
      throw Error(
        (submitted ? "回读不一致或未完成" : "操作结果待确认") +
          " · " +
          status +
          " · " +
          c.operationId,
      );
    } finally {
      this.pending.delete(id);
    }
  }
}
