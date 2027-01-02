"""Offline Chromium regression. All endpoints intercepted, no cloud identity or real data."""
import base64
import shutil
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2] / "app/admin_r32"
ORIGIN = "https://console.invalid"
ROLES = "COVER_HERO HERO IDENTIFICATION ECO GEAR SKILL".split()
CSP = "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'"


def exercise(browser, width, owner):
    ctx = browser.new_context(viewport={"width": width, "height": 900}, service_workers="block")
    p = ctx.new_page()
    p.set_default_timeout(4000)
    errors, writes, paths = [], [], []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("dialog", lambda d: d.accept())
    png = p.evaluate("document.createElement('canvas').toDataURL().split(',')[1]")
    specimen = dict(id="black_carp", name_cn="青鱼")
    profile = dict(id="u1", nickname="白••", catches=1, species_count=1)
    record = dict(id="c1", user_id="u1", species_id="black_carp", species_name="青鱼")
    stage = "initial"
    current = "c36"
    # This only tests front-end sequencing. Real WebAuthn is covered by owner_test.sh.
    p.add_init_script("""Object.defineProperty(navigator, 'credentials', {value: {
      get: async () => ({id:'fixture', type:'public-key', response:{signature:new Uint8Array([1])}})
    }})""")

    def route(r):
        nonlocal stage, current
        req = r.request
        path = urlsplit(req.url).path
        paths.append(path)
        assert req.url.startswith(ORIGIN + "/")
        assert "/r35/" not in path
        if path == "/admin/":
            html = (ROOT / "index.html").read_text()
            flags = 'data-preflight="1" ' + ('data-writes="1" ' if owner else "")
            html = html.replace("<html ", "<html " + flags).replace(
                '<script defer src="ui.js">', '<script defer src="/public/session.js"></script><script defer src="ui.js">')
            return r.fulfill(body=html, content_type="text/html; charset=utf-8", headers={"Content-Security-Policy": CSP})
        if path in ("/admin/ui.js", "/admin/style.css", "/public/session.js"):
            return r.fulfill(path=ROOT / ("web/session.js" if path.startswith("/public/") else path.split("/")[-1]))
        if path == "/auth/session":
            return r.fulfill(json=dict(devices=[], remaining=600))
        if req.method == "POST":
            assert owner and req.headers["x-csrf"] == "test" and req.headers["x-r323"] == "1"
            assert req.headers["idempotency-key"]
            writes.append(path)
            if path == "/auth/write-options":
                return r.fulfill(json={"challenge": "AQID"})
            if path == "/admin/write/v1/upload":
                assert b'black_carp' in req.post_data_buffer and b'HERO' in req.post_data_buffer
                stage = "publish"
                return r.fulfill(json=dict(state="DRAFT"))
            assert path == "/admin/write/v1/" + stage
            assert req.post_data_json["credential"]["id"] == "fixture"
            assert req.post_data_json["body"]["role"] == "HERO"
            current, stage = ("301", "restore") if stage == "publish" else ("c36", "done")
            return r.fulfill(json=dict(state="ACTIVE"))
        assert path.startswith("/admin/api/v1/")
        key = path.split("/v1/")[1]
        if key.startswith("media/asset/"):
            return r.fulfill(body=base64.b64decode(png), content_type="image/png")
        if key == "asset-history/black_carp/HERO":
            assert owner
            entries = [] if stage in ("initial", "done") else [dict(action=stage, id="record", ref="c36")]
            return r.fulfill(json=dict(current=current, entries=entries, expected="token", csrf="test"))
        if key == "asset-history/black_carp/HERO/record":
            return r.fulfill(json={"image":png})
        slots = [dict(**specimen, role=k, state="存在" if k=="HERO" else "未绑定",
                      ref=current if k=="HERO" else None) for k in ROLES]
        payload = {
            "me":dict(media=True, account="Owner", revision="local"),
            "slots":dict(items=slots, historical=[]),
            "asset-journal":dict(items=[dict(key="black_carp/HERO", pending=stage=="publish", action="upload")]),
            "overview":dict(users=1, catches=1, species=1, active_slots=1),
            "users":dict(items=[profile]), "users/u1":profile,
            "catches":dict(items=[record]), "catches/c1":record,
            "species/black_carp":dict(**specimen, slots={"HERO":current},versions=[]),
            "gaps":dict(items=[]),
        }
        assert key in payload, key
        r.fulfill(json=payload[key])

    ctx.route("**/*", route)
    p.goto(ORIGIN + "/admin/#species")
    p.locator('[data-slot="black_carp/HERO"] canvas[width]').wait_for()
    assert p.locator(".thumb").count() == 6
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    p.locator('[data-slot="black_carp/HERO"]').click()
    p.get_by_text("青鱼 · 鱼种概览", exact=True).wait_for()
    if owner:
        d = p.locator(".guideEditor")
        d.get_by_text("当前版本 c36", exact=True).wait_for()
        d.locator('[aria-label="操作原因"]').fill("离线验证")
        d.locator('input[type=file]').set_input_files(dict(name="test.png", mimeType="image/png",buffer=base64.b64decode(png)))
        d.locator("canvas").first.wait_for()
        d.get_by_text("上传并保存草稿").click()
        d.get_by_text("待发布草稿",exact=True).wait_for()
        d.get_by_text("关闭",exact=True).click()
        for tab, selector, button, result in [
            ("鱼种资产中心", '.tile[title="black_carp/HERO"]', "确认发布","301"),
            ("发布记录", '.records td button', "回退至此版本","c36"),
        ]:
            p.locator("nav").get_by_text(tab).click()
            p.locator(selector).click()
            d.locator('[aria-label="操作原因"]').fill("离线验证")
            assert d.get_by_text(button, exact=True).is_disabled()
            d.get_by_text("核对图片",exact=True).click()
            d.get_by_text(button,exact=True).click()
            d.get_by_text("当前版本 " + result, exact=True).wait_for()
            d.get_by_text("关闭",exact=True).click()
        assert writes == ["/admin/write/v1/upload", "/auth/write-options", "/admin/write/v1/publish",
                          "/auth/write-options", "/admin/write/v1/restore"]
        assert stage == "done"
    else:
        assert not p.locator(".editor input").count()
        p.locator(".editor").get_by_text("关闭").click()
        assert not p.locator('nav a[href="#events"]').count()
    for tab, selector in [("overview",".todos"), ("users","a[href='#users/u1']"),
                          ("users/u1",".profile"), ("catches","a[href='#catches/c1']"),
                          ("catches/c1",".caught"), ("species/black_carp",".preflight"),
                          ("gaps",".preflight"), ("assets?kind=badge",".refEntry")]:
        p.evaluate("hash => location.hash=hash", tab)
        p.locator(selector).first.wait_for()
    assert p.locator(".refEntry").count() == 90
    assert not p.locator(".refEntry button").count()
    for label in ("标准鱼体", "动态鱼体"):
        p.locator(".stat").filter(has_text=label).click()
        assert p.locator(".refEntry").count() == 20
    p.locator("nav").get_by_text("鱼鉴管理").click()
    p.locator(".thumb").first.wait_for()
    p.get_by_placeholder("鱼种 / 拼音").fill("qingyu")
    assert p.locator(".thumb").count() == 6
    p.get_by_placeholder("鱼种 / 拼音").fill("不存在")
    p.get_by_text("暂无匹配记录").wait_for()
    if not owner:
        assert not writes and not any("asset-history" in path or "asset-journal" in path for path in paths)
    assert not errors, errors
    ctx.close()
    print("PASS",width,"owner" if owner else "reader")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        for viewport in (1440, 375):
            for writable in (True, False):
                exercise(browser, viewport, writable)
        browser.close()
