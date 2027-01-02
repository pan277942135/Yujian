"""All source bytes here are generated inside tests, including approval/revocation simulations."""

import uuid
import pytest
from fastapi.testclient import TestClient
from app.entry import app
from app.secure import _cookie_value, COOKIE_NAME
from app.fishpose import (
    android,
    engine,
    storage as store,
    identity_provider as auth,
    source_adapter,
    pilot,
)

A = "/api/legacy/fishpose"


@pytest.fixture
def context(tmp_path, monkeypatch):
    secret = uuid.uuid4().hex
    actor = "test_subject"
    for name, value in dict(
        REGISTRY_DB_URL="sqlite:///:memory:",
        FISHPOSE_ISOLATED="1",
        FISHPOSE_SOURCE_MODE="approved_readonly",
        FISHPOSE_ENABLED="1",
        FISHPOSE_READONLY="0",
        CONSOLE_ACCESS_KEY=secret,
        FISHPOSE_DB_URL="sqlite:///" + str(tmp_path / "fishpose.sqlite3"),
    ).items():
        monkeypatch.setenv(name, value)
    profile = tmp_path / "reviewer.json"
    profile.write_text(store.dump(auth.provision(actor, secret)))
    profile.chmod(0o600)
    auth.init()
    store.migrate()
    raw, body = engine.fixture(0)
    w, h = raw.size
    l, t, x, y = body.getchannel("A").getbbox()
    records = [
        dict(
            id="test",
            version="v1",
            group_key="one",
            species="鳜鱼",
            scene="横持",
            bbox=[l / w, t / h, (x - l) / w, (y - t) / h],
            multi=False,
            edge=False,
            width=w,
            height=h,
            _subject=actor,
        )
    ]
    monkeypatch.setattr(
        source_adapter, "authorized", lambda user: records if user == actor else []
    )
    monkeypatch.setattr(source_adapter, "image", lambda r: raw.convert("RGB"))
    monkeypatch.setattr(android, "segment", lambda im, r: (body, dict(safe=True)))
    c = TestClient(app)
    c.cookies.set(COOKIE_NAME, _cookie_value(secret))
    assert c.get(A + "/summary").status_code == 401
    c.cookies.set(auth.COOKIE, auth.login(secret))
    yield c, records
    c.close()


def post(c, path, data, status=200, key=None):
    csrf = c.get(A + "/summary").json()["csrf"]
    res = c.post(
        A + path,
        json=data,
        headers={
            "Origin": "http://testserver",
            "X-CSRF-Token": csrf,
            "Idempotency-Key": key or uuid.uuid4().hex,
        },
    )
    assert res.status_code == status, res.text[:120]
    return res.json()


def version(r):
    return {
        **{
            k: r[k]
            for k in (
                "mask_version",
                "instance_version",
                "prediction_id",
                "display_token",
            )
        },
        "base_revision": r["revision"],
    }


def rows(c):
    return c.get(A + "/instances").json()["items"]


def test_single(context):
    if not engine.node_path():
        pytest.skip("Node runtime required")
    c, records = context
    assert pilot.step()
    assert not pilot.step()
    (r,) = rows(c)
    assert r["can_direction"]
    path = "/assignments/" + r["assignment_id"] + "/revisions"
    data = dict(
        version(r),
        points=r["prediction"]["points"][:3] + [None] * 6,
        displayed=[1, 2, 3],
        action="confirm_direction",
    )
    post(c, path, data, 409)
    assert (
        c.get(r["thumb"]).status_code == 200
        and c.get(r["mask_thumb"]).status_code == 200
    )
    post(c, path, dict(data, displayed=[1, 2]), 422)
    post(c, path, dict(data, actor="spoof"), 422)
    key = uuid.uuid4().hex
    done = post(c, path, data, key=key)
    assert done["status"] == "direction_reviewed" and not any(done["points"][3:])
    assert post(c, path, data, key=key)["revision"] == 1
    post(c, path, data, 409)
    undo = post(c, path, dict(version(done), action="undo_last"))
    assert undo["can_direction"] and undo["revision"] == 2
    assert not pilot.step()
    with store.database() as db:
        assert db.execute("select count(*) from fp_case").fetchone()[0] == 0
        assert db.execute("select count(*) from fp_assignment").fetchone()[0] == 1
    post(c, "/datasets/freeze", {}, 403)
    post(c, "/exports", {}, 403)
    records.clear()
    assert rows(c) == []
    for k in ("media", "thumb", "mask", "mask_thumb"):
        assert c.get(r[k]).status_code == 404
    post(c, path, data, 404, key=key)
    post(c, "/logout", {})
    assert c.get(A + "/summary").status_code == 401


def test_missing_runtime(context, monkeypatch):
    c, records = context

    def fail(*_):
        raise RuntimeError("BLOCKED_ASSET")

    monkeypatch.setattr(android, "segment", fail)
    assert pilot.step()
    (r,) = rows(c)
    assert r["manual_only"] and not r["mask"] and r["solo_status"] == "failed"
    post(c, "/instances/" + r["id"] + "/retry", {})
    assert pilot.step()
    ps = [dict(x=0.22, y=0.34, v=2, reviewed=True)] + [None] * 8
    path = "/assignments/" + r["assignment_id"] + "/revisions"
    draft = post(
        c, path, dict(version(r), mode="three", action="save_draft", points=ps)
    )
    assert draft["status"] == "draft"
    assert rows(c)[0]["points"][0]["x"] == 0.22
    assert post(c, "/datasets/preflight", {})["count"] == 0
    post(c, "/instances/" + r["id"] + "/retry", {}, 409)
    records[0]["version"] = "v2"
    assert rows(c) == []
    pilot.reconcile()
    (fresh,) = rows(c)
    assert fresh["id"] != r["id"] and not fresh["revision"]
    assert c.get(r["media"]).status_code == 404
    with store.database() as db:
        assert db.execute("select count(*) from fp_revision").fetchone()[0] == 1


def test_lease_and_revocation(context, monkeypatch):
    c, records = context

    def revoke(*_):
        records.clear()
        raise RuntimeError("withdrawn")

    monkeypatch.setattr(android, "segment", revoke)
    pilot.reconcile()
    with store.database(True) as db:
        db.execute("update fp_work set state='running',until=0,lease='expired'")
    assert pilot.step()
    assert not rows(c)
    with store.database() as db:
        assert db.execute("select state from fp_work").fetchone()[0] == "stale"
        assert db.execute("select count(*) from fp_prediction").fetchone()[0] == 0


def test_unscored_box_single_only(context, monkeypatch):
    if not engine.node_path():
        pytest.skip("Requires Node")
    c, records = context
    mask = engine.fixture(0)[1]
    monkeypatch.setattr(
        android,
        "segment",
        lambda *_: (
            mask,
            dict(quality="UNSCORED", geometryPassed=True, safe=False, risks=[]),
        ),
    )
    pilot.reconcile()
    assert rows(c)[0]["solo_status"] == "preparing"
    assert pilot.step()
    (r,) = rows(c)
    assert r["can_direction"] and r["confirmed_box_only"] and not r["safe"]
    path = "/assignments/" + r["assignment_id"] + "/revisions"
    c.get(r["media"])
    c.get(r["mask"])
    body = dict(
        version(r),
        action="confirm_direction",
        displayed=[1, 2, 3],
        points=r["prediction"]["points"][:3] + [None] * 6,
    )
    body["points"][0]["x"] += 0.001
    result = post(c, path, body)
    assert result["corrected"] and result["review_basis"] == "human_reviewed_assisted"
    assert c.get(A + "/summary").json()["counts"]["corrected"] == 1


def test_subject_rotation(context):
    c, _ = context
    profile = store.target().parent / "reviewer.json"
    profile.write_text(
        store.dump(auth.provision("different_subject", uuid.uuid4().hex))
    )
    assert c.get(A + "/summary").status_code == 401
    for _ in range(6):
        with pytest.raises(Exception) as e:
            auth.login("invalid")
        assert e.value.status_code == 401
    with pytest.raises(Exception) as e:
        auth.login("invalid")
    assert e.value.status_code == 429


def test_open_review_can_detect_revocation_even_with_same_queue_size(context):
    c, records = context
    pilot.reconcile()
    (old,) = rows(c)
    assert c.get(A + "/summary").json()["visible_assignments"] == [old["assignment_id"]]
    records[0]["version"] = "new-grant"
    pilot.reconcile()
    (new,) = rows(c)
    assert old["assignment_id"] != new["assignment_id"]
    assert c.get(A + "/summary").json()["visible_assignments"] == [new["assignment_id"]]
    records.clear()
    assert c.get(A + "/summary").json()["visible_assignments"] == []


def test_mobile_review_clears_open_editor_on_revoke(context):
    import os
    from urllib.parse import urlsplit

    if not os.getenv("FISHPOSE_PARITY"):
        pytest.skip("Requires Chromium")
    from playwright.sync_api import sync_playwright

    client, records = context
    pilot.reconcile()
    errors = []

    def serve(route):
        url = urlsplit(route.request.url)
        if url.netloc != "testserver" or route.request.method != "GET":
            return route.abort()
        res = client.get(url.path + "?" + url.query)
        route.fulfill(
            status=res.status_code,
            content_type=res.headers.get("content-type", "application/octet-stream"),
            body=res.content,
        )

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN") or None)
        page = browser.new_page(
            viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True
        )
        page.set_default_timeout(12000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("**/*", serve)
        page.goto("http://testserver/legacy/fishpose/review")
        card = page.locator(".card")
        card.wait_for()
        assert card.bounding_box()["y"] < 300
        assert not page.locator("#approveM").is_visible()
        card.locator(".photo").click()
        page.locator("#editor[open]").wait_for()
        page.wait_for_load_state("networkidle")
        records.clear()
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        page.get_by_text("预览已锁定").wait_for()
        assert card.count() == 0
        assert not page.locator("#editor").is_visible()
        assert not errors
        browser.close()
