"""Run only on a disposable preview launched by scripts.fishpose.preview."""

import argparse, os, time, statistics, hashlib, sqlite3, math
from pathlib import Path
from playwright.sync_api import sync_playwright


def state(base):
    with sqlite3.connect(
        (base / "legacy.sqlite3").as_uri() + "?mode=ro", uri=True
    ) as db:
        summary = {}
        for (name,) in db.execute("select name from sqlite_master where type='table'"):
            sql = 'select * from "' + name.replace('"', '""') + '"'
            hashes = sorted(
                hashlib.sha256(repr(t).encode()).digest() for t in db.execute(sql)
            )
            summary[name] = (len(hashes), hashlib.sha256(b"".join(hashes)).hexdigest())
        return summary


def p95(a):
    return round(sorted(a)[math.ceil(len(a) * 0.95) - 1], 1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--port", type=int, default=8418)
    opt = parser.parse_args()
    base = opt.directory.resolve()
    assert (base / "fishpose.sqlite3").is_file()
    before = state(base)
    url = "http://127.0.0.1:" + str(opt.port)
    lab = url + "/legacy/fishpose"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
        p = browser.new_page(viewport={"width": 1440, "height": 930}, has_touch=True)
        p.set_default_timeout(9000)
        errors = []
        blocked = []
        p.on("pageerror", lambda e: errors.append(str(e)[:100]))

        def route(r):
            q = r.request
            if q.url.startswith(url + "/") and (
                q.method in ("GET", "HEAD")
                or q.url == url + "/login"
                or q.url.startswith(url + "/api/legacy/fishpose/")
            ):
                r.continue_()
            else:
                blocked.append(q.method)
                r.abort()

        p.route("**/*", route)
        p.goto(url + "/legacy")
        p.locator("input[name=access_key]").fill((base / "console.key").read_text())
        p.locator("button").first.click()
        p.wait_for_url(url + "/")
        for path in [
            "/legacy",
            "/review/bulk",
            "/datasets",
            "/training",
            "/debug/fish-completion-lab",
        ]:
            t = time.monotonic()
            resp = p.goto(url + path)
            print(
                "legacy",
                path,
                resp.status,
                round((time.monotonic() - t) * 1000),
                flush=True,
            )
            assert resp.ok
        p.goto(url + "/legacy")
        p.locator('a[href="/legacy/fishpose"]').click()
        p.locator(".metrics").wait_for()
        for route_name in [
            "samples",
            "compare",
            "cases",
            "training",
            "datasets",
            "prelabel",
        ]:
            p.goto(lab + "/" + route_name)
            if route_name == "training":
                p.get_by_text("本阶段未开放训练", exact=True).wait_for()
            else:
                p.locator("#identity").filter(has_text="合成").wait_for()
            assert p.locator("header.app-nav a.active").count() == 1
        for w in (360, 390, 1280, 1440):
            p.set_viewport_size(dict(width=w, height=844))
            t = time.monotonic()
            p.goto(lab + "/review")
            p.locator(".photo").first.wait_for()
            p.locator(".card input:enabled").first.wait_for()
            print(
                "review",
                w,
                "first_ms",
                round((time.monotonic() - t) * 1000),
                flush=True,
            )
            assert p.locator(".photo").count() == 24
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
            if w < 400:
                p.locator(".photo").first.tap()
                p.locator("#approveE:enabled").wait_for()
                p.locator("#editCanvas").tap()
                p.locator("#undoE").tap()
                p.keyboard.press("Escape")
                if p.locator("#batchDialog").is_visible():
                    p.locator("#bok").click()
                p.locator("#editor").wait_for(state="hidden")
        p.locator(".photo").first.click()
        p.locator("#approveE:enabled").wait_for()
        client = p.context.new_cdp_session(p)
        for key in ("h", "b", "Shift+ArrowRight"):
            p.keyboard.press(key)
            p.locator("#undoE:enabled").click()
            assert p.evaluate("document.activeElement.id") == "editCanvas"
        for _ in range(3):
            p.locator("#zoom").tap()
            rect = p.locator("#editCanvas").bounding_box()
            for event, delta in (("touchStart", 0), ("touchMove", 13), ("touchEnd", 0)):
                touches = (
                    []
                    if event == "touchEnd"
                    else [
                        dict(
                            x=rect["x"] + rect["width"] / 2 + delta,
                            y=rect["y"] + rect["height"] / 2,
                        )
                    ]
                )
                client.send(
                    "Input.dispatchTouchEvent", dict(type=event, touchPoints=touches)
                )
            p.locator("#undoE:enabled").tap()
        client.send("Performance.enable")

        def heap():
            return round(
                next(
                    x["value"]
                    for x in client.send("Performance.getMetrics")["metrics"]
                    if x["name"] == "JSHeapUsedSize"
                )
                / 1048576,
                1,
            )

        samples = [heap()]
        flips = []
        saves = []
        for i in range(100):
            n = i % 46
            nxt = n + 2 if n < 23 else 46 - n
            start = time.monotonic()
            p.locator("#next" if n < 23 else "#last").click()
            p.locator("#approveE:enabled").wait_for()
            assert "/review/demo-%03d?" % nxt in p.url, (i, p.url)
            flips.append((time.monotonic() - start) * 1000)
            samples.append(heap())
        print(
            "flip P95 ms",
            p95(flips),
            "heap start peak end MiB",
            samples[0],
            max(samples),
            samples[-1],
            flush=True,
        )
        for i in range(30):
            p.keyboard.press("1")
            p.keyboard.press("ArrowRight" if i % 2 == 0 else "ArrowLeft")
            start = time.monotonic()
            with p.expect_response(lambda r: r.url.endswith("/revisions")) as event:
                p.locator("#draft").click()
            assert event.value.ok, event.value.status
            p.locator("#draft:enabled").wait_for()
            saves.append((time.monotonic() - start) * 1000)
        print("save P95 ms", p95(saves), flush=True)
        item = event.value.json()
        p.reload()
        p.locator("#approveE:enabled").wait_for()
        assert "草稿" in p.locator("#editState").inner_text()
        # Reopen a persisted point, zoom around it and compare the drag with the
        # server's authoritative normalized coordinates, using independent axes.
        p.keyboard.press("1")
        p.locator("#zoom").click()
        canvas = p.locator("#editCanvas")
        box = canvas.bounding_box()
        width, height = canvas.evaluate("c=>[c.clientWidth,c.clientHeight]")
        scale = min(width / item["width"], height / item["height"]) * 2
        x, y = box["x"] + width / 2, box["y"] + height / 2
        p.mouse.move(x, y)
        p.mouse.down()
        p.mouse.move(x + 11, y + 6, steps=3)
        p.mouse.up()
        with p.expect_response(lambda r: r.url.endswith("/revisions")) as drag:
            p.locator("#draft").click()
        assert drag.value.ok
        p.reload()
        p.locator("#approveE:enabled").wait_for()
        after = p.request.get(
            url + "/api/legacy/fishpose/instances/" + item["id"]
        ).json()
        err = max(
            abs(
                (after["points"][0][a] - item["points"][0][a]) * item[dim]
                - delta / scale
            )
            for a, dim, delta in [("x", "width", 11), ("y", "height", 6)]
        )
        print("2x drag normalized readback error px", round(err, 4), flush=True)
        assert err <= 1
        p.keyboard.press("Escape")
        p.locator("#editor").wait_for(state="hidden")
        p.locator("#selectAll").check()
        p.locator("#approveM").click()
        p.locator("#bok").click()
        p.locator("#undoB:enabled").wait_for()
        p.locator("#undoB").click()
        p.get_by_text("撤销成功", exact=False).first.wait_for()
        print(
            "errors", errors, "blocked outbound or legacy writes", blocked, flush=True
        )
        assert not errors and not blocked
        browser.close()
    assert before == state(base)
    print("Legacy ordered content unchanged across", len(before), "tables")


if __name__ == "__main__":
    main()
