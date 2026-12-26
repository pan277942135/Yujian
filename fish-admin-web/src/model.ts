export const roles = [
  "COVER_HERO",
  "HERO",
  "IDENTIFICATION",
  "ECO",
  "GEAR",
  "SKILL",
];
export const labels = [
  "鱼鉴环水下封面",
  "鱼种概览",
  "识别特征",
  "生态习性",
  "钓具装备",
  "作钓技巧",
];
export type Asset = {
  role: string;
  url: string;
  thumb?: string;
  v: number;
  sha: string;
  size: number;
  w: number;
  h: number;
  type: string;
  time: string;
  history?: string;
  state?: string;
};
export type Fish = { id: string; name: string; assets: Asset[] };
export function project(f: Fish) {
  const conflicts = f.assets.filter(
    (a) =>
      !roles.includes(a.role) ||
      f.assets.filter((b) => b.role === a.role).length > 1,
  );
  const slots = roles.map((r, i) => {
    const a = f.assets.find((x) => x.role === r);
    const state = !a
      ? "缺图"
      : conflicts.includes(a)
        ? "冲突"
        : a.state ||
          (!a.url
            ? "缺图"
            : a.size > (i ? 400 : 200) * 1024
              ? "体积超标"
              : "已发布");
    return { a: state === "冲突" ? undefined : a, state };
  });
  return {
    ...f,
    slots,
    conflicts,
    count: slots.filter((s) => s.a?.url).length,
  };
}
export function catalog(
  data: Fish[],
  q = "",
  filter = "全部",
  page = 1,
  limit = 20,
) {
  const unique = new Map<string, Fish>();
  for (const f of data)
    if (f.id.trim()) {
      const old = unique.get(f.id);
      if (!old) unique.set(f.id, f);
      else if (JSON.stringify(old) !== JSON.stringify(f))
        unique.set(f.id, { ...old, assets: [...old.assets, ...f.assets] });
    }
  const all = [...unique.values()]
    .sort((a, b) => a.id.localeCompare(b.id, "en", { numeric: true }))
    .map(project);
  const matches = all.filter(
    (f) =>
      (f.name + f.id).toLowerCase().includes(q.trim().toLowerCase()) &&
      (filter === "全部" ||
        (filter === "冲突" && f.conflicts.length) ||
        f.slots.some((s) => s.state === filter)),
  );
  return {
    all,
    total: all.length * 6,
    size: matches.length,
    rows: matches.slice((page - 1) * limit, page * limit),
  };
}
