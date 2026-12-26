export function inspect(bytes: Uint8Array, name: string, mime: string) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.length);
  const tag = (p: number, n = 4) =>
    String.fromCharCode(...bytes.slice(p, p + n));
  const kind =
    tag(0, 8) === "\x89PNG\r\n\x1a\n"
      ? "png"
      : tag(0, 3) === "\xff\xd8\xff"
        ? "jpeg"
        : tag(0) === "RIFF" && tag(8) === "WEBP"
          ? "webp"
          : "";
  if (
    !kind ||
    mime !== "image/" + kind ||
    name.split(".").pop()?.toLowerCase().replace(/^jpg$/, "jpeg") !== kind
  )
    throw Error("文件签名、扩展名或类型错误");
  let w = 0,
    h = 0;
  if (kind === "png") {
    w = view.getUint32(16);
    h = view.getUint32(20);
    for (let p = 8; p < bytes.length; p += 8 + view.getUint32(p) + 4)
      if (tag(p + 4) === "acTL") throw Error("拒绝动画");
  } else if (kind === "jpeg") {
    for (let p = 2; p + 8 < bytes.length;) {
      if (bytes[p] !== 255) break;
      const code = bytes[p + 1];
      if ([192, 193, 194].includes(code)) {
        h = view.getUint16(p + 5);
        w = view.getUint16(p + 7);
        break;
      }
      if (code === 218) break;
      p += 2 + view.getUint16(p + 2);
    }
  } else {
    for (let p = 12; p + 8 <= bytes.length;) {
      const n = view.getUint32(p + 4, true),
        t = tag(p + 4);
      if (t === "ANIM" || t === "ANMF" || (t === "VP8X" && bytes[p + 8] & 2))
        throw Error("拒绝动画");
      if (t === "VP8X") {
        w = 1 + (view.getUint32(p + 12, true) & 0xffffff);
        h = 1 + (view.getUint32(p + 15, true) & 0xffffff);
      }
      if (t === "VP8 " && !w) {
        w = view.getUint16(p + 14, true) & 16383;
        h = view.getUint16(p + 16, true) & 16383;
      }
      if (t === "VP8L" && !w) {
        const a = view.getUint32(p + 9, true);
        w = 1 + (a & 16383);
        h = 1 + ((a >>> 14) & 16383);
      }
      p += 8 + n + (n % 2);
    }
  }
  if (!w || !h || Math.max(w, h) > 8192 || w * h > 16000000)
    throw Error("尺寸超限或文件损坏");
}
export async function processFile(
  file: File,
  card: boolean,
  compress: boolean,
) {
  if (file.size > 12 * 1024 * 1024) throw Error("超过 12 MB");
  inspect(new Uint8Array(await file.arrayBuffer()), file.name, file.type);
  const img = await createImageBitmap(file, { imageOrientation: "from-image" });
  try {
    const scale = compress
      ? Math.min(
          1,
          (card ? 1080 : 720) / img.width,
          card ? 1 : 960 / img.height,
        )
      : 1;
    const w = Math.max(1, Math.round(img.width * scale)),
      h = Math.max(1, Math.round(img.height * scale));
    if (!compress) return { blob: file, w, h };
    const c = document.createElement("canvas");
    c.width = w;
    c.height = h;
    const ctx = c.getContext("2d")!;
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(img, 0, 0, w, h);
    const blob = await new Promise<Blob>((resolve, reject) =>
      c.toBlob(
        (b) => (b ? resolve(b) : reject(Error("编码失败"))),
        file.type === "image/png" ? "image/png" : "image/webp",
        0.92,
      ),
    );
    if (blob.size > 12582912) throw Error("编码后超过 12 MB");
    return { blob, w, h };
  } finally {
    img.close();
  }
}
