"""Real anonymous checks only. Never bind a test passkey to a deployed service."""

from pathlib import Path
import glob, os, json, time
from playwright.sync_api import sync_playwright

URL = "https://yujian-r32-web-675975160410.asia-east1.run.app"
out = Path.home() / "yujian-backend/evidence/gcp-r32/browser-323"
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=glob.glob(
            os.path.expanduser(
                "~/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"
            )
        )[0]
    )
    for width in [1440, 375]:
        context = browser.new_context(viewport={"width": width, "height": 860})
        page = context.new_page()
        page.set_default_timeout(20000)
        errors = []
        page.on("pageerror", lambda e: errors.append(type(e).__name__))
        res = page.goto(URL + "/")
        assert (
            res.status == 200
            and "no-store" in res.headers["cache-control"]
            and "frame-ancestors 'none'" in res.headers["content-security-policy"]
        )
        page.locator("#login").wait_for()
        page.screenshot(path=out / f"login-{width}.png")
        assert page.evaluate("window.isSecureContext && !!window.PublicKeyCredential")
        assert page.evaluate("document.body.scrollWidth <= window.innerWidth")
        if width == 1440:
            codes = page.evaluate(
                """async()=>Promise.all(['me','overview','users','users/1','catches','catches/1','species','gaps','health','media/catch/1'].map(async p=>(await fetch('/admin/api/v1/'+p,{headers:{'X-R32-Identity':'fake','X-Goog-Authenticated-User-Email':'fake','Authorization':'Bearer mobile'}})).status))"""
            )
            print("anonymous and spoofed", codes, flush=True)
            assert set(codes) == {401}
            assert (
                page.evaluate(
                    "async()=> (await fetch('/auth/revoke',{method:'POST'})).status"
                )
                == 403
            )
            assert (
                page.evaluate("async()=> (await fetch('/auth/session')).status") == 401
            )
            assert (
                page.evaluate(
                    "async()=> (await fetch('/admin/write/v1/assets',{method:'POST'})).status"
                )
                == 403
            )
        page.locator("summary").click()
        page.locator("#start").click()
        page.locator("output").wait_for()
        assert (
            page.evaluate(
                "async()=> (await fetch('/auth/options',{method:'POST',headers:{'Content-Type':'application/json','X-R323':'1'},body:JSON.stringify({register:true})})).status"
            )
            == 403
        )
        page.locator("#bind").click()
        page.get_by_text("验证未通过", exact=False).wait_for()
        assert not errors
        page.goto(URL + "/admin/")
        assert page.url == URL + "/"
        print(width, "login rendered, owner gate enforced", flush=True)
        context.close()
    browser.close()
