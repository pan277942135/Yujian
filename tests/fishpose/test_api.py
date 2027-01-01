"""Isolated, generated fish only. Never start the Legacy lifespan or touch its data."""

import uuid, json, os
import pytest
from fastapi.testclient import TestClient
from app.entry import app
from app.fishpose import storage as store, domain
from app.secure import COOKIE_NAME, _cookie_value

A = "/api/legacy/fishpose"


@pytest.fixture
def client(monkeypatch, tmp_path):
    key = uuid.uuid4().hex
    for k, v in dict(
        REGISTRY_DB_URL="sqlite:///:memory:",
        FISHPOSE_ISOLATED="1",
        FISHPOSE_SOURCE_MODE="fixture",
        FISHPOSE_ENABLED="1",
        FISHPOSE_READONLY="0",
        FISHPOSE_ACTOR="local",
        FISHPOSE_ROLE="admin",
        CONSOLE_ACCESS_KEY=key,
        FISHPOSE_DB_URL="sqlite:///" + str(tmp_path / "fishpose.sqlite3"),
    ).items():
        monkeypatch.setenv(k, v)
    store.migrate()
    with store.database(True) as db:
        domain.seed(db, 6)
    c = TestClient(app)
    c.cookies.set(COOKIE_NAME, _cookie_value(key))
    yield c
    c.close()


def post(c, path, b, key=None, code=200, **headers):
    token = c.get(A + "/summary").json()["csrf"]
    response = c.post(
        A + path,
        json=b,
        headers={
            "Origin": "http://testserver",
            "X-CSRF-Token": token,
            "Idempotency-Key": key or uuid.uuid4().hex,
            **headers,
        },
    )
    assert response.status_code == code, response.text[:200]
    return response.json()


def payload(row, action="submit", mode="six"):
    pts = [
        dict(x=x, y=y, v=2, reviewed=True) if x else None
        for x, y in [
            (0.1, 0.5),
            (0.9, 0.5),
            (0.5, 0.2),
            (0.2, 0.45),
            (0, 0),
            (0, 0),
            (0.75, 0.5),
            (0, 0),
            (0.5, 0.7),
        ]
    ]
    return dict(
        base_revision=row["revision"],
        mask_version=row["mask_version"],
        instance_version=row["instance_version"],
        prediction_id=row["prediction_id"],
        mode=mode,
        action=action,
        points=pts,
    )


def item(c, n=1):
    r = c.get(A + f"/instances/demo-{n:03d}")
    assert r.status_code == 200, r.text[:180]
    return r.json()


def submit(c, r, **kw):
    return post(
        c, "/assignments/" + r["assignment_id"] + "/revisions", payload(r), **kw
    )


def test_guards(client, monkeypatch):
    c = client
    for page in (
        "",
        "/samples",
        "/review",
        "/review/demo-001",
        "/datasets",
        "/cases",
        "/prelabel",
        "/training",
        "/compare",
    ):
        res = c.get("/legacy/fishpose" + page)
        assert res.status_code == 200 and res.text.count('href="/legacy/fishpose"') == 1
    r = item(c)
    assert "no-store" in c.get(r["thumb"]).headers["cache-control"]
    post(c, "/bulk", {}, code=403, Origin="https://elsewhere.invalid")
    post(c, "/bulk", {}, code=403, **{"X-CSRF-Token": "bad"})
    monkeypatch.setenv("FISHPOSE_ACTOR", "unassigned")
    assert c.get(r["media"]).status_code == 404
    submit(c, r, code=404)
    monkeypatch.setenv("FISHPOSE_READONLY", "1")
    post(c, "/bulk", {}, code=403)
    monkeypatch.setenv("FISHPOSE_SOURCE_MODE", "approved_readonly")
    assert c.get(A + "/summary").status_code == 403
    monkeypatch.setenv("FISHPOSE_ENABLED", "0")
    assert c.get(A + "/summary").status_code == 404
    monkeypatch.setenv("FISHPOSE_ENABLED", "1")
    c.cookies.clear()
    assert c.get(A + "/summary").status_code == 401
    monkeypatch.delenv("CONSOLE_ACCESS_KEY")
    assert c.get(A + "/summary").status_code == 401


def test_revision_and_concurrency(client):
    c = client
    # Two overlapping instance records share a single synthetic frame.
    with store.database(True) as db:
        db.execute(
            "update fp_instance set source=(select source from fp_instance where id='demo-001'),multi=1 where id in ('demo-001','demo-002')"
        )
    other = item(c, 2)
    old = c.get(other["mask"]).content
    r = item(c)
    key = uuid.uuid4().hex
    x = submit(c, r, key=key)
    assert x["complete"] and x["revision"] == 1
    assert submit(c, r, key=key) == x
    submit(c, r, code=409)
    post(
        c,
        "/assignments/" + r["assignment_id"] + "/revisions",
        payload(r, "hold"),
        key=key,
        code=409,
    )
    body = payload(x)
    body["points"][6] = None
    post(c, "/assignments/" + r["assignment_id"] + "/revisions", body, code=422)
    path = "/instances/" + r["id"] + "/masks"
    changed = post(
        c,
        path,
        dict(mask_version=1, strokes=[dict(x=0.5, y=0.5, radius=0.01, erase=True)]),
    )
    assert (
        changed["stale"]
        and changed["mask_version"] == 2
        and changed["prediction"] is None
    )
    assert item(c, 2) == other and c.get(other["mask"]).content == old
    submit(c, x, code=409)
    assert c.get(r["mask"] + "&version=1").content != c.get(r["mask"]).content


def test_bulk(client):
    if not domain.engine.node_path():
        pytest.skip("Requires Node")
    c = client

    page = c.get(A + "/instances").json()["items"]

    def entry(n):
        r = item(c, n)
        return dict(
            payload(r),
            assignment_id=r["assignment_id"],
            visible=True,
            page_token=next(
                i["page_token"]
                for i in page
                if i["assignment_id"] == r["assignment_id"]
            ),
        )

    rows = [entry(n) for n in (1, 2, 5, 6)]
    post(
        c,
        "/bulk",
        dict(items=[dict(rows[0], page_token=rows[1]["page_token"])]),
        code=409,
    )
    rows[1]["base_revision"] = 5
    post(c, "/bulk", dict(items=rows * 7), code=422)
    ans = post(c, "/bulk", dict(items=rows))
    assert [e["status"] for e in ans["results"]] == [
        "success",
        "conflict",
        "skipped",
        "skipped",
    ]
    assert item(c)["status"] == "direction_reviewed" and not item(c)["complete"]
    retry = post(c, "/bulk", dict(items=[entry(2)]))
    assert retry["results"][0]["status"] == "success"
    assert item(c)["revision"] == 1 and item(c, 2)["revision"] == 1
    path = "/bulk/" + ans["id"] + "/undo"
    assert post(c, path, {})["results"][0]["status"] == "success"
    assert item(c)["status"] == "pending" and item(c)["revision"] == 2
    assert post(c, path, {})["results"][0]["status"] == "conflict"


def test_freeze_revoke(client):
    c = client
    r = item(c)
    submit(c, r)
    args = dict(name="synthetic-D1", kind="complete", batch_id="demo")
    view = post(c, "/datasets/preflight", args)
    assert view["count"] == 1
    f = dict(args, digest=view["digest"], confirm=True)
    submit(c, item(c, 2))
    post(c, "/datasets/freeze", f, code=409)
    f["digest"] = post(c, "/datasets/preflight", args)["digest"]
    with store.database(True) as db:
        db.execute("update fp_source set group_key='same'")
    assert "重复组" in post(c, "/datasets/preflight", args)["issues"]
    post(c, "/datasets/freeze", f, code=409)
    with store.database(True) as db:
        db.execute("update fp_source set group_key=id")
    f["digest"] = post(c, "/datasets/preflight", args)["digest"]
    did = post(c, "/datasets/freeze", f)["id"]
    for fmt in ("csv", "jsonl", "coco"):
        eid = post(c, "/exports", dict(dataset_id=did, format=fmt))["id"]
        content = c.get(A + "/exports/" + eid)
        assert content.status_code == 200
        if fmt == "coco":
            a = content.json()["annotations"][0]
            assert (
                len(a["keypoints"]) == 27
                and a["num_keypoints"] == 6
                and a["keypoints"][0] == 64
            )
        if fmt == "jsonl":
            assert len(content.text.splitlines()) == 2
    with store.database(True) as db:
        db.execute("update fp_source set withdrawn=1")
    assert (
        c.get(A + "/exports/" + eid).status_code == 404
        and c.get(r["thumb"]).status_code == 404
    )


def test_blind_fixture(client, monkeypatch):
    c = client
    r = item(c)
    bid = post(c, "/batches", dict(name="synthetic", ids=[r["id"]], mode="blind"))["id"]
    post(c, "/batches/" + bid + "/assign", dict(reviewers=["a", "a"]), code=422)
    post(c, "/batches/" + bid + "/assign", dict(reviewers=["a", "b"]))
    assert c.get(r["media"]).status_code == 404
    check = post(
        c, "/datasets/preflight", dict(name="blind", kind="complete", batch_id=bid)
    )
    assert "双标未完成裁决" in check["issues"]
    # Test-only distinct server principals, no real review credentials.
    for actor in ["a", "b"]:
        monkeypatch.setenv("FISHPOSE_ACTOR", actor)
        monkeypatch.setenv("FISHPOSE_ROLE", "reviewer")
        x = item(c)
        assert not x["prediction"] and not x["mask"] and x["blind"]
        assert not c.get(A + "/history/" + x["id"]).json()["items"]
        submit(c, x)
    monkeypatch.setenv("FISHPOSE_ACTOR", "local")
    monkeypatch.setenv("FISHPOSE_ROLE", "judge")
    rows = c.get(A + "/history/" + r["id"]).json()["items"]
    assert len(rows) == 2
    post(
        c,
        "/cases/" + r["id"] + "/resolve",
        dict(assignment_id=rows[0]["assignment_id"], revision=1, reason="synthetic"),
    )
    assert item(c)["status"] == "adjudicated"


def test_jobs(client):
    c = client
    post(c, "/jobs", dict(type="train", batch_id="demo"), code=422)
    j = post(c, "/jobs", dict(type="prepare", batch_id="demo"))
    assert c.get(A + "/jobs/" + j["id"]).json()["done"] == 6


def test_worker_resume_cancel_retry(client):
    from app.fishpose import tasks

    actor = "local"
    args = dict(type="prepare", batch_id="demo")
    with store.database(True) as db:
        jid = tasks.enqueue(db, actor, args)["id"]
        tasks.control(db, actor, jid, "pause")
    tasks.run(actor, jid)
    with store.database(True) as db:
        assert tasks.job(db, actor, jid)["done"] == 0
        tasks.control(db, actor, jid, "resume")
        db.execute("update fp_instance set version=version+1 where id='demo-001'")
    tasks.run(actor, jid)
    with store.database(True) as db:
        view = tasks.jobview(tasks.job(db, actor, jid))
        assert (view["done"], view["failed"]) == (5, 1)
        tasks.control(db, actor, jid, "retry")
        assert len(json.loads(tasks.job(db, actor, jid)["todo"])) == 1
        tasks.control(db, actor, jid, "cancel")
    tasks.run(actor, jid)
    with store.database() as db:
        assert tasks.job(db, actor, jid)["state"] == "cancelled"


def test_partial_slots(client):
    r = item(client)
    data = payload(r)
    data["points"][0].update(v=1)
    data["points"][1].update(v=0, reason="occluded")
    path = "/assignments/" + r["assignment_id"] + "/revisions"
    post(client, path, data)
    x = item(client)
    assert x["status"] == "partial" and not x["complete"]
    assert len(x["points"]) == 9 and x["points"][1]["v"] == 0
    assert x["points"][1]["x"] == 0 and None in x["points"]
    assert (
        post(
            client,
            "/datasets/preflight",
            dict(name="full", kind="complete", batch_id="demo"),
        )["count"]
        == 0
    )
