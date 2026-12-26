// The server generates an exact allowlist from published objects. Never turn
// arbitrary URLs into proxy parameters, and never guess an object by slot.
export function mediaPath(
  ref: unknown,
  species: string,
  approved: ReadonlyMap<string, string> = new Map(),
) {
  if (typeof ref !== "string" || !/^[a-zA-Z0-9_-]+$/.test(species)) return "";
  const prefix = "/api/v1/fish/knowledge-media/" + species + "/";
  if (
    ref.startsWith(prefix) &&
    /^[a-zA-Z0-9_-]+\/[a-zA-Z0-9_-]+(?:\.(?:png|webp|jpe?g))?$/.test(
      ref.slice(prefix.length),
    )
  )
    return ref;
  const legacy = "http://81.71.1.11:9001/fish-public/" + species + "/";
  if (
    !ref.startsWith(legacy) ||
    !/^[A-Za-z0-9_-]+\.(png|jpe?g|webp)$/.test(ref.slice(legacy.length))
  )
    return "";
  const path = approved.get(ref);
  return path && /^\/fish-admin\/published\/[a-f0-9]{64}$/.test(path)
    ? path
    : "";
}
