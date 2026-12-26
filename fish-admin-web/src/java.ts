import { mediaPath } from "./media";
import { roles } from "./model";
type RecordValue = Record<string, unknown>;
function object(v: unknown): RecordValue {
  if (!v || typeof v !== "object" || Array.isArray(v))
    throw Error("响应结构不符");
  return v as RecordValue;
}
function data(raw: unknown) {
  const envelope = object(raw);
  if (envelope.code !== "00000") throw Error("服务未确认成功");
  return envelope.data;
}
function identifier(v: unknown) {
  if (typeof v !== "string" || !/^[a-zA-Z0-9_-]{1,128}$/.test(v))
    throw Error("鱼种标识无效");
  return v;
}
export function publicList(raw: unknown) {
  const rows = data(raw);
  if (!Array.isArray(rows)) throw Error("列表结构不符");
  const seen = new Set<string>();
  return rows.map((item) => {
    const row = object(item),
      id = identifier(row.id);
    if (seen.has(id) || typeof row.name_cn !== "string")
      throw Error("鱼种重复或名称缺失");
    seen.add(id);
    return { id, name: row.name_cn, cover: row.cover_image };
  });
}
export function publicDetail(
  row: ReturnType<typeof publicList>[number],
  raw: unknown,
  approved?: ReadonlyMap<string, string>,
) {
  const body = object(data(raw)),
    species = object(body.species);
  if (species.id !== row.id || !Array.isArray(body.cards))
    throw Error("鱼种或卡片结构不符");
  const entries = body.cards.map((value) => {
    const card = object(value);
    const role = card.card_type;
    if (
      role === "COVER_HERO" ||
      typeof role !== "string" ||
      (card.type != null && card.type !== role)
    )
      throw Error("卡片角色冲突");
    return { role, item: card };
  });
  if (body.cover != null)
    entries.push({ role: "COVER_HERO", item: object(body.cover) });
  if (entries.some((x) => x.item.species_id !== row.id))
    throw Error("跨鱼种绑定");
  const unknown = entries
    .filter((x) => !roles.includes(x.role))
    .map((x) => x.role);
  const slots = roles.map((role) => {
    const matches = entries.filter((x) => x.role === role);
    const item = matches.length === 1 ? matches[0].item : undefined;
    const ref = item?.image_url;
    // Only render same-origin HTTPS API media. Preserve the distinction between
    // an inaccessible legacy object and a genuinely missing reference.
    const safe = mediaPath(ref, row.id, approved);
    const state =
      matches.length > 1
        ? "冲突"
        : !ref
          ? "缺图"
          : item?.status !== "ACTIVE"
            ? "状态待核实"
            : !safe
              ? "媒体地址未受信"
              : "公开可读";
    return {
      role,
      state,
      url: state === "公开可读" ? safe : "",
      binding: item?.id,
    };
  });
  const cover = body.cover == null ? null : object(body.cover).image_url;
  return {
    id: row.id,
    slots,
    unknown,
    coverMatches: cover === row.cover && cover === species.cover_image,
  };
}
export type IdentityProvider = {
  session: () => Promise<{ expiresAt: number; canRead: boolean }>;
  login: (returnPath: string) => Promise<void>;
  logout: () => Promise<void>;
};
export function returnPath(path: string) {
  return /^\/fish-admin\/(?:[a-zA-Z0-9_-]+(?:\/[0-5])?)?$/.test(path)
    ? path
    : "/fish-admin/";
}
export class JavaReader {
  constructor(private auth: IdentityProvider) {}
  async read(id?: string) {
    const session = await this.auth.session();
    if (!Number.isFinite(session.expiresAt) || session.expiresAt <= Date.now())
      throw Error("会话已过期");
    if (session.canRead !== true) throw Error("无读取权限");
    const path =
      "/api/v1/fish/species" +
      (id === undefined ? "" : "/" + identifier(id) + "/detail");
    const response = await fetch(path, {
      cache: "no-store",
      redirect: "error",
      mode: "same-origin",
      credentials: "same-origin",
      signal: AbortSignal.timeout(10000),
    }).catch(() => {
      throw Error("连接中断或超时");
    });
    if (response.status === 401) throw Error("会话已过期");
    if (response.status === 403) throw Error("无读取权限");
    if (!response.ok) throw Error("服务请求失败 " + response.status);
    const raw: unknown = await response.json().catch(() => {
      throw Error("响应不是 JSON");
    });
    if (session.expiresAt <= Date.now()) throw Error("会话已过期");
    return raw;
  }
}
