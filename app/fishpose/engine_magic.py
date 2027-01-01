"""Optional offline CPU InteractiveSegmenter bridge for already approved images.

Call from the bounded preparation worker, never the request event loop.
The private runtime and all model bytes stay outside the application tree.
No detector, guessed mask, download or user-provided file path is supported.
"""

import base64
import hashlib
import json
import math
import os
from pathlib import Path
from threading import BoundedSemaphore

from PIL import Image

_SHA = "38431bc66b883404e8397f74c3579404315b9b52b04a46c6346fe906a7309b03"
_KEY = "@mediapipe/tasks-vision@1.5.0"
_LIMIT = BoundedSemaphore(1)
_WORKER = Path(__file__).with_name("kernel") / "infer.js"


def prompt(boxes, sel):
    if type(sel) is not int or not 0 <= sel < len(boxes):
        raise ValueError("INVALID_SELECTION")
    normalized = []
    for box in boxes:
        if len(box) != 4 or not all(
            type(v) in (float, int) and math.isfinite(v) for v in box
        ):
            raise ValueError("INVALID_BOX")
        x, y, w, h = box
        if min(x, y) < 0 or min(w, h) <= 0 or x + w > 1 or y + h > 1:
            raise ValueError("INVALID_BOX")
        normalized.append({"x": x, "y": y, "w": w, "h": h})
    x, y, w, h = boxes[sel]
    points = [
        {"x": x + w * (t if w >= h else 0.5), "y": y + h * (0.5 if w >= h else t)}
        for t in (0.32, 0.50, 0.68)
    ]
    return {
        "manual": True,
        "sel": sel,
        "boxes": normalized,
        "strokes": [{"brushMode": 1, "isCompleted": True, "point": points}],
    }


def _assets():
    root = Path(os.getenv("FISHPOSE_MAGIC_DIR", ""))
    digest = os.getenv("FISHPOSE_MAGIC_MANIFEST_SHA256", "")
    if not root.is_absolute() or not digest:
        raise RuntimeError("BLOCKED_ASSET")
    try:
        manifest = (root / "manifest.json").read_bytes()
        if hashlib.sha256(manifest).hexdigest() != digest:
            raise ValueError()
        approved = json.loads(manifest)
        if approved["runtime"] != _KEY or approved["licensed"] is not True:
            raise ValueError()
        result = {}
        for key, name in [
            ("mpjs", "vision_bundle.js"),
            ("loader", "vision_wasm_internal.js"),
            ("mpbin", "vision_wasm_internal.wasm"),
        ]:
            data = (root / name).read_bytes()
            if not data or hashlib.sha256(data).hexdigest() != approved["sha256"][name]:
                raise ValueError()
            result[key] = data
        model = b"".join(
            (root / f"magic_touch_v2_int8.task.part-{i:02d}").read_bytes()
            for i in range(4)
        )
        if len(model) != 30_525_312 or hashlib.sha256(model).hexdigest() != _SHA:
            raise ValueError()
        return {**result, "model": model}, digest
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise RuntimeError("BLOCKED_ASSET") from exc


def _run(work, args, assets):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("BLOCKED_ASSET") from exc
    # Intercept every request in an offline context. Only the in-memory asset
    # map is readable. All worker URL objects die with the one-shot context.
    base = "https://fishpose.invalid/"
    assets = {base + k: v for k, v in assets.items()}
    assets[base] = b"<!doctype html><title>offline</title>"
    assets[base + "worker"] = _WORKER.read_bytes()
    assets[base + "image"] = work.convert("RGBA").tobytes()

    def send(route):
        path = route.request.url
        if path not in assets:
            return route.abort()
        mime = {
            base: "text/html",
            base + "worker": "text/javascript",
            base + "mpbin": "application/wasm",
            base + "loader": "text/javascript",
            base + "mpjs": "text/javascript",
        }.get(path, "application/octet-stream")
        route.fulfill(
            status=200,
            content_type=mime,
            body=assets[path],
            headers={"Cache-Control": "no-store"},
        )

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=os.getenv("CHROMIUM_BIN") or None, env={"LANG": "C.UTF-8"}
        )
        try:
            ctx = browser.new_context(service_workers="block", offline=True)
            ctx.route("**/*", send)
            page = ctx.new_page()
            page.goto(base, timeout=10000)
            return page.evaluate(
                """async ({args,w,h})=>{
              const worker=new Worker('/worker')
              try {
                const assets={}
                for(const name of ['mpjs','mpbin','loader','model'])
                  assets[name]=await (await fetch('/'+name)).blob()
                const pixels=new Uint8ClampedArray(await (await fetch('/image')).arrayBuffer())
                const out=await new Promise((resolve,reject)=>{
                  const timer=setTimeout(()=>reject(Error('SEG_TIMEOUT')),30000)
                  worker.onerror=()=>reject(Error('SEG_ERROR'))
                  worker.onmessage=({data})=>{
                    if(data.phase)return
                    clearTimeout(timer)
                    if(data.kind!=='mask'||data.w!==w||data.h!==h||data.sel!==args.sel||
                       data.mask.length!==w*h)return reject(Error('BAD_MASK'))
                    resolve(data)
                  }
                  worker.postMessage({...args,id:'target',assets,im:new ImageData(pixels,w,h)})
                })
                let bytes=''
                for(let i=0;i<out.mask.length;i+=8192)
                  bytes+=String.fromCharCode(...out.mask.subarray(i,i+8192))
                return {alpha:btoa(bytes),encodeMs:out.et,segmentMs:out.st}
              } finally {worker.terminate()}
            }""",
                {"args": args, "w": work.width, "h": work.height},
            )
        finally:
            browser.close()


def segment(work: Image.Image, boxes, sel=0):
    """boxes is a list of confirmed normalized [x,y,w,h] on the upright image."""
    args = prompt(boxes, sel)
    if min(work.size) < 16 or max(work.size) > 1280 or work.getexif().get(274, 1) != 1:
        raise ValueError("BAD_FRAME")
    if not _LIMIT.acquire(blocking=False):
        raise RuntimeError("SEG_BUSY")
    try:
        assets, digest = _assets()
        try:
            result = _run(work, args, assets)
        except RuntimeError:
            raise
        except Exception as exc:
            raise RuntimeError("SEG_ERROR") from exc
        mask = Image.frombytes(
            "L", work.size, base64.b64decode(result.pop("alpha"), validate=True)
        )

        def hits(box):
            x, y, w, h = box
            roi = mask.crop(
                (
                    math.floor(x * work.width),
                    math.floor(y * work.height),
                    math.ceil((x + w) * work.width),
                    math.ceil((y + h) * work.height),
                )
            )
            return sum(roi.histogram()[130:])

        overlaps = [hits(box) for box in boxes]
        if not overlaps[sel] or any(
            n >= overlaps[sel] for i, n in enumerate(overlaps) if i != sel
        ):
            raise ValueError("VERIFY_INSTANCE")
        rgba = work.convert("RGBA")
        rgba.putalpha(mask)
        return rgba, dict(
            origin="MagicTouch V2 INT8",
            modelSha256=_SHA,
            runtime=_KEY,
            manifestSha256=digest,
            **args,
            **result,
        )
    finally:
        _LIMIT.release()
