"""Isolated integration only. Launched by scripts/ac_pg15.py, never by ordinary test discovery."""

from pathlib import Path

import pytest
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError

from app import db as database
from app.db import SessionLocal as Session
from app.models import AppUser, FishCatch
from app.achievements.history import begin_shadow, switch, drain, migrate
from app.achievements.store import require_lab, install, lock, append, one, execute, archive, digest
from app.achievements.worker import consume


@pytest.fixture(scope="module", autouse=True)
def isolated_schema():
    with Session.begin() as db:
        require_lab(db)
        root = Path(__file__).resolve().parents[1] / "schemas"
        for file in [
            "0020_user_catches_mvp_v1",
            "0021_platform_v1",
            "0023_qwen_bside_visual_v1",
            "0024_bside_asset_registry_v1",
            "0024_fish_bside_generation_v1",
            "0025_pose_natural_orientation_v2",
            "0026_account_privacy_v1",
            "0033_catch_metadata_p0_v1",
        ]:
            db.connection().exec_driver_sql((root / (file + ".sql")).read_text())
    database.init_db(seed_assets=False)
    with Session.begin() as db:
        assert one(db, "SELECT to_regclass('ac.archive') AS ac").ac is None
        assert not list(db.scalars(select(AppUser)))
        for name in ["one", "two", "tx10", "slow"]:
            db.add(AppUser(id=name, username=name, nickname=name, password_hash="unused"))
        db.flush()
        db.add(catch("one", "old"))
        db.add(catch("one", "old2"))
    assert sum(item["count"] for item in migrate(Session)) == 2
    with Session() as db:
        assert "IS NOT NULL" in install(db, apply=True)
        db.rollback()
    with Session.begin() as db:
        assert one(db, "SELECT to_regclass('ac.archive') AS ac").ac is None
        for _ in range(2):
            install(db, apply=True)
        inspector = inspect(db.connection())
        assert {c.name for c in FishCatch.__table__.columns} <= {
            c["name"] for c in inspector.get_columns("fish_catches")
        }
        assert (
            one(
                db,
                "SELECT count(*) n FROM pg_indexes WHERE tablename='fish_catches' AND indexdef LIKE '%client_record_id%'",
            ).n
            == 1
        )
        assert (
            one(
                db,
                "SELECT count(*) n FROM information_schema.columns WHERE table_schema='ac' AND table_name='fact' AND numeric_scale=6",
            ).n
            == 2
        )
        assert (
            one(
                db,
                "SELECT count(*) n FROM pg_constraint WHERE conrelid='ac.evidence'::regclass AND contype='f'",
            ).n
            == 2
        )
    assert [sum(item["count"] for item in migrate(Session, apply=True)) for _ in range(3)] == [2, 0, 0]
    assert drain(Session, "one") == 2


def catch(owner, cid):
    return FishCatch(
        id=cid,
        user_id=owner,
        image_url="lab",
        image_object_name="lab/" + cid,
        species_id="grass_carp",
        species_name="grass",
        model_version="lab",
        confidence=1,
    )


def save(db, owner, cid):
    a = lock(db, owner)
    row = catch(owner, cid)
    db.add(row)
    data = dict(id=cid, seq=a.head + 1, revision=1, active=True, origin="LIVE", species="grass_carp")
    return append(db, a, "CREATE", digest(data), row=row, data=data, op_id="op" + cid)


def test_TX1_TX2_outbox_and_pause(monkeypatch):
    with pytest.raises(RuntimeError):
        with Session.begin() as db:
            save(db, "two", "first")
            raise RuntimeError("injected after outbox")
    with Session.begin() as db:
        assert db.get(FishCatch, "first") is None
        assert save(db, "two", "first").seq == 1
    with pytest.raises(IntegrityError):
        with Session.begin() as db:
            execute(db, "INSERT INTO ac.identity VALUES('two','alias','x','old')")
    with pytest.raises(RuntimeError):
        with Session.begin() as db:
            consume(db, "two")
            raise RuntimeError("injected before result commit")
    with Session.begin() as db:
        assert archive(db, "two").computed == 0
    assert drain(Session, "two") == 1
    assert drain(Session, "two") == 0


def test_TX10_checkpoint_and_rollback():
    with Session.begin() as db:
        for i in range(100):
            save(db, "tx10", str(i))
        original = archive(db, "tx10").generation
        target = begin_shadow(db, "tx10")
    assert drain(Session, "tx10") == 100
    with Session.begin() as db:
        for _ in range(5):
            assert consume(db, "tx10", shadow=target)
    with Session.begin() as db:
        assert begin_shadow(db, "tx10") == target
        assert save(db, "tx10", "101").seq == 101
    with pytest.raises(RuntimeError, match="catch up"):
        with Session.begin() as db:
            switch(db, "tx10", target)
    assert drain(Session, "tx10", shadow=target) == 96
    assert drain(Session, "tx10") == 1
    with Session.begin() as db:
        assert switch(db, "tx10", target)
        assert not switch(db, "tx10", target)
        assert save(db, "tx10", "102").seq == 102
    assert drain(Session, "tx10") == drain(Session, "tx10", shadow=original) == 1
    with Session.begin() as db:
        for gen in [original, target, original]:
            assert switch(db, "tx10", gen)
        assert one(db, "SELECT count(*) n FROM ac.delivery WHERE owner='tx10'").n == 102
        assert (
            one(db, "SELECT count(*) n FROM ac.delivery WHERE owner='tx10' AND claimed_at IS NOT NULL").n
            == 0
        )
        assert one(db, "SELECT count(*) n FROM ac.generation WHERE owner='tx10'").n == 2
        print(
            "plan",
            *[
                r[0]
                for r in execute(db, "EXPLAIN SELECT * FROM ac.change WHERE owner='tx10' AND seq=102")
            ],
        )


def test_worker_never_reads_future_and_retries(monkeypatch):
    with Session.begin() as db:
        save(db, "slow", "s1")
        save(db, "slow", "s2")
    monkeypatch.delenv("AC_WORKER")
    with Session.begin() as db:
        with pytest.raises(RuntimeError, match="disabled"):
            consume(db, "slow")
        assert archive(db, "slow").computed == 0
    monkeypatch.setenv("AC_WORKER", "1")
    with Session.begin() as db:
        consume(db, "slow")
        a = archive(db, "slow")
        assert a.computed == 1 and a.head == 2
        target = one(db, "SELECT state FROM ac.generation WHERE owner='slow'")
        assert list(target.state["facts"]) == ["s1"]
    assert drain(Session, "slow") == 1
    with Session.begin() as db:
        assert one(db, "SELECT count(*) n FROM ac.event WHERE owner='slow'").n == 1
        assert one(db, "SELECT count(*) n FROM ac.evidence WHERE owner='slow' AND id='s1'").n == 1


C = "/api/v1/catches"
A = "/api/v1/achievements"


@pytest.fixture
def client(monkeypatch):
    import secrets
    from types import SimpleNamespace
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app import catches_api as legacy
    from app.achievements.api import laboratory_router
    from app.auth_api import create_access_token

    class Bucket:
        def test_iam_permissions(self, permissions, **kw):
            return permissions

    monkeypatch.setenv("USER_JWT_SECRET", secrets.token_hex(32))
    monkeypatch.setenv("AC_API", "1")
    monkeypatch.setattr(legacy, "get_bucket_name", lambda: "lab")
    monkeypatch.setattr(legacy.storage, "Client", lambda: SimpleNamespace(bucket=lambda _: Bucket()))
    monkeypatch.setattr(
        legacy,
        "_find_uploaded_blob",
        lambda user, uid: (None, SimpleNamespace(name=legacy._upload_object_name(user.id, uid, ".jpg"))),
    )
    app = FastAPI()
    app.include_router(laboratory_router(database.engine))
    paths = app.openapi()["paths"]
    assert {"get", "post"} <= paths[C].keys()
    assert {"patch", "delete", "get"} <= paths[C + "/{catch_id}"].keys()
    assert A + "/changes" in paths and A + "/journal-open" in paths
    with TestClient(app) as http:

        def authenticate(owner):
            with Session.begin() as db:
                user = db.get(AppUser, owner)
                if not user:
                    user = AppUser(id=owner, username=owner, nickname=owner, password_hash="unused")
                    db.add(user)
                    db.flush()
                return {"Authorization": "Bearer " + create_access_token(user)}

        http.auth_for = authenticate
        yield http


def body(i, sp="grass_carp", **kwargs):
    from uuid import uuid4

    return (
        dict(
            image_upload_id=str(uuid4()),
            species_id=sp,
            species_name=sp,
            model_version="lab",
            confidence=1,
            client_record_id=f"k{i}",
            op_id=f"o{i}",
            installation_id="device",
            origin="LIVE",
            evidence=dict(
                species_key=sp,
                species_state="CONFIRMED",
                time_confirmed=True,
                precision="DAY",
                local_day=f"2026-05-{i:02d}",
            ),
        )
        | kwargs
    )


def test_TX1_TX2_live_api(client, monkeypatch):
    from app.achievements import api

    assert client.get(A + "/snapshot").status_code == 401
    u, v = client.auth_for("api1"), client.auth_for("api2")
    assert client.get(C + "/capabilities", headers=u).json()["achievements"]["sync"]
    payload = body(1)
    original = api.append

    def fail(*args, **kwargs):
        original(*args, **kwargs)
        raise RuntimeError("interrupted")

    with monkeypatch.context() as change:
        change.setattr(api, "append", fail)
        with pytest.raises(RuntimeError, match="interrupted"):
            client.post(C, headers=u, json=payload)
    assert client.get(C, headers=u).json() == []
    result = client.post(C, headers=u, json=payload)
    assert result.status_code == 200, result.text
    saved = result.json()
    assert saved["commit_seq"] == 1
    assert client.post(C, headers=u, json=payload).json() == saved
    assert client.post(C, headers=u, json=payload | dict(length_cm="10")).status_code == 409
    assert (
        client.post(C, headers=u, json=payload | dict(op_id="other", length_cm="10")).status_code == 409
    )
    assert client.post(C, headers=v, json=payload).status_code == 200
    assert client.get(C + "/" + saved["catch_id"], headers=v).status_code == 404
    assert client.get(C + "/by-client-record/k1", headers=u).json()["id"] == saved["catch_id"]
    assert client.get(C + "/statistics", headers=u).json()["total_catches"] == 1
    assert client.get(C + "/" + saved["catch_id"] + "/bside-status", headers=u).status_code == 200
    group = A + "/groups/" + saved["group_id"]
    assert client.get(group, headers=u).json()["state"] == "PROCESSING"
    claim = dict(consumption_id="t", installation_id="device")
    assert client.post(group + "/claim", headers=v, json=claim).status_code == 404
    assert drain(Session, "api1") == drain(Session, "api2") == 1
    assert client.get(group, headers=u).json()["state"] == "READY"
    assert client.post(group + "/claim", headers=u, json=claim | {"installation_id": "wrong"}).json() == {
        "granted": False
    }
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(4) as pool:
        assert (
            sum(
                pool.map(
                    lambda _: client.post(group + "/claim", headers=u, json=claim).json()["granted"],
                    range(4),
                )
            )
            == 1
        )
    for _ in range(2):
        assert client.post(group + "/seen", headers=u).json() == {"seen": True}


def test_TX3_TX4_works(client):
    import json
    from zipfile import ZipFile

    with ZipFile("docs/achievements/AC_DEV_01_02/AC_V1.zip") as f:
        traces = json.loads(f.read("fixtures/traces.json"))
    for case in traces[2:4]:
        owner = case["id"]
        headers = client.auth_for(owner)
        for i, sp in enumerate(case["species"], 1):
            saved = client.post(C, headers=headers, json=body(i, sp)).json()
        assert drain(Session, owner) == len(case["species"])
        group = client.get(A + "/groups/" + saved["group_id"], headers=headers).json()
        assert group["primary"] == group["card"] == case["last"]["primary"]
        assert {e["code"] for e in group["events"]} == set(case["last"]["codes"])
        assert len(group["summary"]) <= 2
        if owner == "TX3":
            assert {e["work"] for e in group["events"] if e["work"]} == set(case["last"]["works"])


def test_TX5_delete_and_restore(client):
    u = client.auth_for("tx5")
    payload = body(1)
    saved = client.post(C, headers=u, json=payload).json()
    cid = saved["catch_id"]
    drain(Session, "tx5")
    first = client.get(A + "/snapshot", headers=u).json()

    def a02(snapshot):
        return next(e for e in snapshot["records"] if e.get("code") == "A02" and e["type"] == "event")

    event = a02(first)
    assert first["representative"] is None
    selection = dict(slot_key=event["slot"], variant_key=None, profile_revision=0, op_id="wear")
    for _ in range(2):
        assert (
            client.put(A + "/representative", headers=u, json=selection).json()["profile_revision"] == 1
        )
    drain(Session, "tx5")
    assert (
        client.put(A + "/representative", headers=u, json=selection | dict(op_id="wear2")).status_code
        == 409
    )
    with Session.begin() as db:
        db.get(FishCatch, cid).bside_status = "GENERATING"
    assert client.delete(C + "/" + cid, headers=u).status_code == 409
    with Session.begin() as db:
        db.get(FishCatch, cid).bside_status = "NONE"
    op = dict(op_id="del", base_revision=1)
    for _ in range(2):
        assert client.request("DELETE", C + "/" + cid, headers=u, json=op).status_code == 204
    assert client.get(C + "/" + cid, headers=u).status_code == 404
    assert client.post(C, headers=u, json=payload).status_code == 410
    assert client.get(A + "/snapshot", headers=u).status_code == 409
    drain(Session, "tx5")
    assert (
        client.get(A + "/snapshot", headers=u, params=dict(snapshot_id=first["snapshot_id"])).status_code
        == 410
    )
    removed = client.get(A + "/changes", headers=u, params={"cursor": first["cursor"]}).json()
    assert any(
        r["state"] == "DELETED" for b in removed["batches"] for r in b["records"] if r["type"] == "catch"
    )
    assert client.get(A + "/snapshot", headers=u).json()["profile_revision"] == 2
    restored = client.post(
        C + "/" + cid + "/restore", headers=u, json=dict(op_id="restore", base_revision=2)
    ).json()
    assert restored["revision"] == 3
    drain(Session, "tx5")
    final = client.get(A + "/snapshot", headers=u).json()
    assert final["representative"] is None and a02(final)["event_id"] == event["event_id"]
    assert client.get(A + "/groups/" + restored["group_id"], headers=u).json()["state"] == "SILENT"

    assert client.get(A + "/groups/" + saved["group_id"], headers=u).json()["state"] == "SILENT"


def test_TX6_verified_guest(client):
    u, v = client.auth_for("tx6"), client.auth_for("other")
    payload = body(1, client_record_id="guest_1", origin="IMPORT", import_id="claim")
    assert client.post(C, headers=u, json=payload).status_code == 404
    with Session.begin() as db:
        lock(db, "tx6")
        execute(
            db,
            "INSERT INTO ac.guest(archive_id,source,owner,import_id) VALUES('g1','guest_1','tx6','claim')",
        )
    first = client.post(C, headers=u, json=payload).json()
    assert client.post(C, headers=v, json=payload).status_code == 404
    assert client.get(C + "/by-client-record/guest_1", headers=v).status_code == 404
    assert first == client.post(C, headers=u, json=payload).json()
    assert drain(Session, "tx6") == 1
    assert client.get(A + "/groups/" + first["group_id"], headers=u).json()["state"] == "SILENT"


def test_TX7_cursor(client):
    u, v = client.auth_for("tx7"), client.auth_for("other")
    client.post(C, headers=u, json=body(1))
    drain(Session, "tx7")
    head = client.get(A + "/snapshot?limit=1", headers=u).json()
    assert not head["complete"] and not head["cursor"]
    client.post(C, headers=u, json=body(2, "mud_carp"))
    drain(Session, "tx7")
    p = dict(snapshot_id=head["snapshot_id"], offset=head["next_offset"])
    tail = client.get(A + "/snapshot", headers=u, params=p).json()
    assert tail["complete"] and tail["head_seq"] == 1
    url = A + "/changes?cursor=" + tail["cursor"]
    assert client.get(url, headers=v).status_code == 410
    first = client.get(url, headers=u).json()
    assert first["batches"] == client.get(url, headers=u).json()["batches"]
    assert len(first["batches"]) == 1 and first["batches"][0]["result_seq"] == 2
    with Session.begin() as db:
        execute(db, "UPDATE ac.cursor SET expires=now() WHERE owner='tx7'")
    assert client.get(url, headers=u).status_code == 410


def test_TX9_precision_edit_legacy(client):
    u = client.auth_for("tx9")
    first = body(1, length_cm="49.999999", weight_kg="0.499999999")
    for patch in (dict(length_cm="49.9999999"), dict(weight_kg="NaN"), dict(awards=["E08"])):
        assert client.post(C, headers=u, json=first | patch).status_code == 422
    assert client.post(C, headers=u, json=first).status_code == 200
    second = body(
        2,
        length_cm="50",
        weight_kg="0.5",
        evidence=first["evidence"],
        classifier_result=dict(weight_kg=10),
    )
    created = client.post(C, headers=u, json=second).json()
    drain(Session, "tx9")
    group = client.get(A + "/groups/" + created["group_id"], headers=u).json()
    assert {v["code"] for v in group["events"]} == {"B05", "B06"}
    url = C + "/" + created["catch_id"]
    op = dict(op_id="update", base_revision=1, changed_fields={"weight_kg": None})
    result = client.patch(url, headers=u, json=op).json()
    assert result["catch"]["weight_kg"] is None and result["catch"]["length_cm"] == 50
    assert client.patch(url, headers=u, json=op).json() == result
    assert client.patch(url, headers=u, json=op | {"op_id": "stale"}).status_code == 409
    assert drain(Session, "tx9") == 1
    legacy = {
        k: v for k, v in body(3).items() if k not in ("evidence", "op_id", "origin", "installation_id")
    }
    out = client.post(C, headers=u, json=legacy)
    assert out.status_code == 200
    assert client.post(C, headers=u, json=legacy).json() == out.json()
    assert drain(Session, "tx9") == 1
    assert client.get(A + "/groups/" + out.json()["group_id"], headers=u).json()["state"] == "SILENT"
    for _ in range(2):
        assert client.post(A + "/journal-open", headers=u, json=dict(op_id="open")).status_code == 200
    assert drain(Session, "tx9") == 1
