"""In-memory browser transport. No socket listener, real credentials, remote media or signing."""

import hashlib, io, json, os, secrets, tempfile
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
from fastapi.testclient import TestClient


def run(base, chrome):
    os.environ.clear()
    import sys

    os.environ.update(
        HOME=str(base),
        PATH=str(Path(sys.executable).parent) + ":/usr/bin:/bin",
        REGISTRY_DB_URL="sqlite:///:memory:",
        FISHPOSE_ISOLATED="1",
        FISHPOSE_ENABLED="1",
        FISHPOSE_SOURCE_MODE="approved_readonly",
        FISHPOSE_READONLY="0",
        CONSOLE_ACCESS_KEY=secrets.token_hex(24),
        FISHPOSE_DB_URL="sqlite:///" + str(base / "fishpose.sqlite3"),
    )
    from app.entry import app
    from app.secure import COOKIE_NAME, _cookie_value, _configured_key
    from app.fishpose import (
        storage as store,
        source_adapter as adapter,
        identity_provider as auth,
        pilot,
        datasets,
    )

    store.migrate()
    auth.init()
    password = secrets.token_urlsafe(32)
    profile = base / "reviewer.json"

    def switch(actor):
        profile.write_text(store.dump(auth.provision(actor, password)))
        profile.chmod(0o600)
        client.cookies.set(auth.COOKIE, auth.login(password))

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME, _cookie_value(_configured_key()))
    switch("test_owner")
    frames = {}
    records = []
    for exif in range(1, 9):
        source = Image.new("RGB", (480, 300), "navy")
        source.putpixel((0, 0), (255, 0, 0))
        meta = source.getexif()
        meta[274] = exif
        out = io.BytesIO()
        source.save(out, format="PNG", exif=meta)
        raw = out.getvalue()
        w, h = (480, 300) if exif < 5 else (300, 480)
        rec = dict(
            id=str(exif),
            version="v1",
            width=w,
            height=h,
            scene="横持",
            bbox=[0, 0, 1, 1],
            edge=True,
            multi=False,
            species="fixture",
            group_key=str(exif),
            _subject="test_owner",
        )
        frames[str(exif)] = adapter._decode(
            raw,
            dict(
                rec,
                orientation=exif,
                size=len(raw),
                sha=hashlib.sha256(raw).hexdigest(),
            ),
        )
        records.append(rec)
    adapter.authorized = lambda actor: records if actor == "test_owner" else []
    adapter.image = lambda r: frames[r["id"]]
    pilot.reconcile()
    with store.database(True) as db:
        db.execute("update fp_work set state='failed',reason='BLOCKED_ASSET'")
    api = "/api/legacy/fishpose"
    root = "http://localhost"
    replay = []
    disconnect = False

    def route(rt):
        nonlocal disconnect
        q = rt.request
        assert q.url.startswith(root + "/")
        headers = {
            k: v
            for k, v in q.headers.items()
            if k in ("origin", "content-type", "idempotency-key", "x-csrf-token")
        }
        result = client.request(
            q.method, q.url, headers=headers, content=q.post_data_buffer
        )
        if q.url.endswith("/revisions"):
            replay.append(headers["idempotency-key"])
            if disconnect:
                disconnect = False
                assert result.status_code == 200
                return rt.abort()
        rt.fulfill(
            status=result.status_code,
            content_type=result.headers.get("content-type", ""),
            body=result.content,
        )

    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chrome)
        p = browser.new_page(
            viewport=dict(width=1280, height=900), device_scale_factor=2
        )
        p.set_default_timeout(5000)
        p.route("**/*", route)
        items = client.get(root + api + "/instances").json()["items"]
        assert len(items) == 8
        for n, r in enumerate(items):
            p.goto(root + "/legacy/fishpose/review/" + r["id"])
            p.locator("#approveE:enabled").wait_for()
            canvas = p.locator("#editCanvas")
            for zoom in (1, 2, 4):
                p.locator("#approveE:enabled").wait_for()
                p.keyboard.press("1")
                assert p.locator("#advice").inner_text().startswith("1 ")
                if zoom > 1:
                    p.locator("#zoom").click()
                box = canvas.bounding_box()
                w, h = canvas.evaluate("c=>[c.clientWidth,c.clientHeight]")
                scale = min(w / r["width"], h / r["height"]) * zoom
                x, y = box["x"] + w / 2, box["y"] + h / 2
                p.mouse.move(x, y)
                p.mouse.down()
                p.mouse.move(x + 7, y + 5, steps=3)
                p.mouse.up()
                if n == 0 and zoom == 1:
                    disconnect = True
                    with p.expect_event(
                        "requestfailed", lambda q: q.url.endswith("/revisions")
                    ):
                        p.locator("#draft").click()
                with p.expect_response(
                    lambda q: q.url.endswith("/revisions")
                ) as response:
                    p.locator("#draft:enabled").click()
                assert response.value.ok, (n, zoom, response.value.status)
                if n == 0 and zoom == 1:
                    assert replay[0] == replay[1]
                saved = client.get(root + api + "/instances/" + r["id"]).json()
                expected = r["points"][0] or dict(x=0.5, y=0.5)
                parsed = json.loads(datasets.encode([saved], "jsonl"))
                coco = json.loads(datasets.encode([parsed], "coco"))["annotations"][0][
                    "keypoints"
                ]
                for i, (k, dim, delta) in enumerate(
                    [("x", "width", 7), ("y", "height", 5)]
                ):
                    errors.append(abs(coco[i] - expected[k] * r[dim] - delta / scale))
                r = saved
            p.reload()
            p.locator("#approveE:enabled").wait_for()
            assert "草稿" in p.locator("#editState").inner_text()
        print(
            "EXIF8 zoom1/2/4 DPR2 max pixel error",
            max(errors),
            "same-key recovery",
            replay[0] == replay[1],
            flush=True,
        )
        assert max(errors) <= 1
        client.cookies.delete(auth.COOKIE)
        p.keyboard.press("1")
        p.keyboard.press("ArrowRight")
        p.locator("#draft").click()
        p.get_by_text("预览已锁定").wait_for()
        switch("other_test_account")
        p.get_by_text("恢复本页").click()
        p.get_by_text("身份已变化", exact=False).wait_for()
        assert (
            p.locator("#main").inner_text() == ""
            and not p.locator("#editor").is_visible()
        )
        assert client.get(root + api + "/instances").json()["total"] == 0
        print("expired session and changed principal cleared")
        browser.close()
    client.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        run(Path(directory), os.environ["CHROMIUM_BIN"])
