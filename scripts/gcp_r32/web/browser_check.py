"""Exercise the real browser WebAuthn API against a local in-memory control plane."""

import glob, os, urllib.request, urllib.error
from playwright.sync_api import sync_playwright

origin = "https://yujian-r32-web-675975160410.asia-east1.run.app"


def route(r):
    a = r.request
    assert a.url.startswith(origin + "/")
    headers = a.all_headers()
    headers["host"] = origin[8:]
    req = urllib.request.Request(
        "http://127.0.0.1:8183" + a.url[len(origin) :],
        data=a.post_data_buffer,
        headers=headers,
        method=a.method,
    )
    try:
        res = urllib.request.urlopen(req, timeout=10)
    except urllib.error.HTTPError as exc:
        res = exc
    h = dict(res.headers.items())
    for key in list(h):
        if key.lower() in ("content-length", "transfer-encoding", "connection"):
            del h[key]
    cookies = res.headers.get_all("set-cookie") or []
    if cookies:
        h["set-cookie"] = "\n".join(cookies)
    r.fulfill(status=res.status, body=res.read(), headers=h)


with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=glob.glob(
            os.path.expanduser(
                "~/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"
            )
        )[0]
    )

    def new(width):
        c = browser.new_context(viewport=dict(width=width, height=820))
        c.route("**/*", route)
        p = c.new_page()
        p.set_default_timeout(4500)
        cdp = c.new_cdp_session(p)
        cdp.send("WebAuthn.enable")
        cdp.send(
            "WebAuthn.addVirtualAuthenticator",
            {
                "options": dict(
                    protocol="ctap2",
                    transport="internal",
                    hasResidentKey=True,
                    hasUserVerification=True,
                    isUserVerified=True,
                    automaticPresenceSimulation=True,
                )
            },
        )
        p.on("pageerror", lambda e: print("page error", e))
        p.on("dialog", lambda d: d.accept())
        p.goto(origin + "/")
        return p

    def post(p, path, body={}):
        return p.evaluate(
            """async ([path,body])=>(await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-R323':'1'},body:JSON.stringify(body)})).status""",
            [path, body],
        )

    def enroll(p, reset=False):
        p.locator("summary").click()
        if reset:
            p.locator("#reset").check()
        p.locator("#start").click()
        p.wait_for_selector("output")
        code = p.locator("output").inner_text()
        assert post(p, "/auth/options", {"register": True}) == 403
        assert post(p, "/test/approve", {"code": code}) == 200
        p.locator("#bind").click()
        try:
            p.get_by_text("绑定成功", exact=False).wait_for()
        except Exception:
            print(p.locator("#result").inner_text())
            raise
        assert post(p, "/auth/options", {"register": True}) == 403

    def login(p):
        p.locator("#login").click()
        p.wait_for_url(origin + "/admin/")
        p.locator("article").first.wait_for()

    p = new(1440)
    assert p.evaluate("async()=> (await fetch('/admin/api/v1/users')).status") == 401
    enroll(p)
    login(p)
    print("first login passed", flush=True)
    q = new(375)
    enroll(q)
    login(q)
    q.get_by_text("设备与会话").click()
    q.get_by_text("移除此密钥").click()
    q.wait_for_url(origin + "/")
    assert p.evaluate("async()=> (await fetch('/admin/api/v1/me')).status") == 401
    login(q)
    q.locator("#logout").click()
    q.wait_for_url(origin + "/")
    assert q.evaluate("async()=> (await fetch('/admin/api/v1/me')).status") == 401
    login(q)
    assert post(q, "/test/idle") == 200
    assert q.evaluate("async()=> (await fetch('/admin/api/v1/me')).status") == 401
    t = new(375)
    enroll(t, True)
    login(t)
    assert (
        len(
            t.evaluate(
                "async()=> (await (await fetch('/auth/session')).json()).devices"
            )
        )
        == 1
    )
    print("multiple devices, revocation, logout, expiration, recovery passed")
    browser.close()
