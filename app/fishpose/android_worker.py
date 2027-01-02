"""One-shot offline browser bridge for unquantized MagicTouch probabilities."""

import os
from pathlib import Path

_WORKER = Path(__file__).with_name("kernel") / "android_float.js"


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
                    if(data.kind!=='mask'||!Number.isInteger(data.w)||!Number.isInteger(data.h)||data.sel!==args.sel||
                       data.w<2||data.h<2||data.w*data.h>4194304||data.mask.length!==data.w*data.h*4)return reject(Error('BAD_MASK'))
                    resolve(data)
                  }
                  worker.postMessage({...args,id:'target',assets,im:new ImageData(pixels,w,h)})
                })
                let bytes=''
                for(let i=0;i<out.mask.length;i+=8192)
                  bytes+=String.fromCharCode(...out.mask.subarray(i,i+8192))
                return {width:out.w,height:out.h,f32:btoa(bytes),encodeMs:out.et,segmentMs:out.st}
              } finally {worker.terminate()}
            }""",
                {"args": args, "w": work.width, "h": work.height},
            )
        finally:
            browser.close()
