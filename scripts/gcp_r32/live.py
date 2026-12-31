"""Automated Google user smoke test, never a substitute for personal browser sign-in."""

import glob, os, json, threading, hashlib, time
from pathlib import Path
from urllib.parse import urlsplit
import preview
from playwright.sync_api import sync_playwright

out = Path(os.environ["OUT"])
url = preview.cli(
    "run",
    "services",
    "describe",
    "yujian-r32-admin",
    "--region=asia-east1",
    "--format=value(status.url)",
)
assert url.startswith("https://yujian-r32-admin-") and url.endswith(".run.app")
preview.host = urlsplit(url).hostname
preview.token = preview.cli("auth", "print-identity-token")
preview.deadline = time.monotonic() + 600
with preview.ThreadingHTTPServer(
    ("127.0.0.1", 8232), preview.Preview
) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(
        executable_path=glob.glob(
            os.path.expanduser(
                "~/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"
            )
        )[0]
    )
    for w in [1440, 375]:
        page = browser.new_page(viewport={"width": w, "height": 850})
        page.set_default_timeout(60000)
        page.goto("http://127.0.0.1:8232/admin/")
        page.locator("article").first.wait_for()
        assert page.locator("#account").inner_text() == preview.cli(
            "auth", "list", "--filter=status:ACTIVE", "--format=value(account)"
        )
        page.screenshot(path=out / f"overview-{w}.png", mask=[page.locator("#account")])
        print("overview", w, flush=True)
        for i in [1, 2, 3]:
            page.locator("nav a").nth(i).click()
            page.locator("table").wait_for()
            page.locator("td a").first.click()
            page.locator("article").first.wait_for()
            print("detail", w, i, flush=True)
        if w == 1440:
            result = page.evaluate(
                """async()=>{const get=async p=>{let r=await fetch('api/v1/'+p);if(!r.ok)throw Error('HTTP '+r.status);return r.json()}
            let report={};for(const name of ['users','catches','species','gaps']){
            let cursor=0,rows=[];do{let r=await get(name+'?limit=20&cursor='+cursor);rows.push(...r.items);cursor=r.next}while(cursor!==null&&cursor<1000)
            report[name]=rows.length
            if(name==='gaps'){report.categories={};for(let r of rows){let k=r.state;report.categories[k]=(report.categories[k]||0)+1}}
            for(let [field,kind] of [['avatar','avatar'],['photo','catch'],['bside','bside']]){
            const row=rows.find(r=>r[field]);if(!row)continue
            const res=await fetch('api/v1/media/'+kind+'/'+row.id)
            report[kind]=[res.status,res.headers.get('Cache-Control'),res.headers.get('Content-Type')]}
            }return report}"""
            )
            print(result, flush=True)
            (out / "live.json").write_text(json.dumps(result))
    page.locator("#logout").click()
    page.get_by_text("已退出预览", exact=False).wait_for()
    browser.close()
