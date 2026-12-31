"""Browser interaction tests using only synthetic, intercepted responses."""

import glob, os
from pathlib import Path
from playwright.sync_api import sync_playwright

base = Path("app/admin_r32")
failed = True


def handle(route):
    global failed
    path = route.request.url.split("/admin/")[1]
    if path in ["", "ui.js", "style.css"]:
        return route.fulfill(path=base / (path or "index.html"))
    if path == "logout":
        return route.fulfill(status=204)
    if path.endswith("/me"):
        return route.fulfill(json={"account": "本地合成", "revision": "TEST"})
    if path.startswith("api/v1/overview"):
        if failed:
            failed = False
            return route.fulfill(status=503)
        return route.fulfill(json={"users": 21, "catches": 1, "species": 1})
    if path.endswith("/users/1?"):
        return route.fulfill(json={"id": "1", "nickname": "示••"})
    if path.endswith("/users?"):
        return route.fulfill(
            json={"items": [{"id": "1", "nickname": "示••"}], "next": 20}
        )
    route.fulfill(json={"items": [], "next": None})


with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=glob.glob(
            os.path.expanduser(
                "~/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"
            )
        )[0]
    )
    for w in [1440, 375]:
        failed = True
        page = browser.new_page(viewport={"width": w, "height": 850})
        page.set_default_timeout(4000)
        page.on("pageerror", lambda e: print(e))
        page.route("**/*", handle)
        page.goto("http://127.0.0.1:8232/admin/")

        def click(t):
            page.get_by_text(t, exact=True).first.click()

        click("重试")
        page.get_by_text("21", exact=True).wait_for()
        page.locator("nav a").nth(1).click()
        page.locator("table").wait_for()
        page.screenshot(path=os.environ["OUT"] + "/synthetic-" + str(w) + ".png")
        click("详情")
        click("返回列表")
        click("下一页")
        page.get_by_text("暂无记录").wait_for()
        click("上一页")
        click("退出")
        page.get_by_text("已退出预览", exact=False).wait_for()
        print(w, "PASS")
    browser.close()
