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
        lambda user, uid: (
            None,
            SimpleNamespace(name=legacy._upload_object_name(user.id, uid, ".jpg"), size=128),
        ),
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
    import os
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
        assert group["mode"] == "LIVE" and group["rules"] == "AC-V1.0-R2.2"
        output = os.getenv("AC_WIRE_DIR")
        if output:
            with (Path(output) / (owner + ".json")).open("x") as f:
                json.dump(group, f, sort_keys=True, ensure_ascii=False, indent=2)
                f.write("\n")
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


def test_TX6_verified_guest(client, monkeypatch):
    from app import catches_api as legacy
    from types import SimpleNamespace

    u, v = client.auth_for("tx6"), client.auth_for("other")
    payload = body(1, client_record_id="guest_1", origin="IMPORT", import_id="claim")
    assert client.post(C, headers=u, json=payload).status_code == 404
    with Session.begin() as db:
        lock(db, "tx6")
        execute(
            db,
            "INSERT INTO ac.guest(archive_id,source,owner,import_id) VALUES('g1','guest_1','tx6','claim')",
        )
    with monkeypatch.context() as temporary:
        temporary.setattr(
            legacy,
            "_find_uploaded_blob",
            lambda user, uid: (
                None,
                SimpleNamespace(name=legacy._upload_object_name(user.id, uid, ".jpg"), size=0),
            ),
        )
        failure = client.post(C, headers=u, json=payload)
        assert failure.status_code == 422 and failure.json()["detail"] == "MEDIA_UNAVAILABLE"
        assert client.get(C + "/by-client-record/guest_1", headers=u).status_code == 404
    first = client.post(C, headers=u, json=payload).json()
    assert client.post(C, headers=v, json=payload).status_code == 404
    unverified = {
        k: v
        for k, v in payload.items()
        if k not in ("origin", "op_id", "installation_id", "import_id", "evidence")
    }
    assert client.post(C, headers=v, json=unverified).status_code == 404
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


def test_TX8_full_archive(client):
    from statistics import median, quantiles
    from time import perf_counter
    from app.achievements.engine import SPECIES, evaluate

    u = client.auth_for("tx8")
    times = []
    for i in range(1, 1001):
        sp = SPECIES[i - 1] if i <= 20 else "pending"
        payload = body(
            1,
            sp,
            client_record_id=f"key{i}",
            op_id=f"create{i}",
            evidence={"species_state": "PENDING"}
            if sp == "pending"
            else {"species_state": "CONFIRMED", "species_key": sp},
        )
        start = perf_counter()
        saved = client.post(C, headers=u, json=payload)
        times.append((perf_counter() - start) * 1000)
        assert saved.status_code == 200 and saved.json()["commit_seq"] == i
    print("save_ms n=1000 P50=%.3f P95=%.3f" % (median(times), quantiles(times, n=100)[94]), flush=True)
    assert client.post(C, headers=u, json=payload).json() == saved.json()
    start = perf_counter()
    assert drain(Session, "tx8") == 1000
    print("drain_s %.3f" % (perf_counter() - start), flush=True)
    init = client.get(A + "/groups/" + saved.json()["group_id"], headers=u).json()
    assert init["primary"] == "D01" and not init["card"]
    cid = saved.json()["catch_id"]
    assert client.delete(C + "/" + cid, headers=u).status_code == 204
    drain(Session, "tx8")
    restore = client.post(
        C + "/" + cid + "/restore", headers=u, json=dict(op_id="back", base_revision=2)
    ).json()
    drain(Session, "tx8")
    assert client.get(A + "/groups/" + restore["group_id"], headers=u).json()["state"] == "SILENT"
    with Session.begin() as db:
        a = archive(db, "tx8")
        state = one(db, "SELECT state FROM ac.generation WHERE owner='tx8'").state
        facts = {r.id: r.data for r in execute(db, "SELECT id,data FROM ac.fact WHERE owner='tx8'")}
        assert len(facts) == 1000 and a.head == a.computed == 1002
        baseline = evaluate(a.epoch, facts, anchor=state["anchor"], proofs=state["proofs"])
        actual = {k: v for k, v in state["entities"]["event"].items() if v["state"] == "ACTIVE"}
        assert baseline.keys() == actual.keys()
        assert all(
            all(actual[k][field] == value for field, value in ref.items()) for k, ref in baseline.items()
        )
        assert len([v for v in actual.values() if v["code"] == "D01" and v["tier"] == 1000]) == 1
        assert len([v for v in actual.values() if v["code"] == "A02"]) == 20
        assert "D01" not in state["entities"]["slot"] and len(state["entities"]["slot"]) <= 50
        print("events", len(actual), "differences 0", flush=True)


def test_Q01_Q02_Q23_journal_before_first_save(client, monkeypatch):
    from datetime import datetime, timezone
    from app.achievements import api

    u = client.auth_for("journal")
    day = datetime(2024, 2, 29, 3, tzinfo=timezone.utc)
    monkeypatch.setattr(api, "utcnow", lambda: day)
    assert client.post(A + "/journal-open", headers=u, json={"op_id": "open0"}).status_code == 200
    saved = client.post(
        C, headers=u, json=body(1, "pending", evidence={"species_state": "PENDING"})
    ).json()
    drain(Session, "journal")

    def codes(receipt):
        group = client.get(A + "/groups/" + receipt["group_id"], headers=u).json()
        return {e["code"] for e in group["events"]}

    assert codes(saved) == {"A01"}
    edit = dict(
        base_revision=1,
        op_id="edit",
        changed_fields={"species_id": "mandarin_fish", "species_name": "mandarin"},
    )
    modified = client.patch(C + "/" + saved["catch_id"], headers=u, json=edit).json()
    drain(Session, "journal")
    assert codes(modified) == {"A02"}
    for day, op, expected in [
        (datetime(2025, 2, 27, 3, tzinfo=timezone.utc), "early", set()),
        (datetime(2025, 2, 28, 3, tzinfo=timezone.utc), "due", {"D05"}),
        (datetime(2025, 2, 28, 4, tzinfo=timezone.utc), "again", set()),
    ]:
        receipt = client.post(A + "/journal-open", headers=u, json=dict(op_id=op)).json()
        drain(Session, "journal")
        assert codes(receipt) == expected


def test_Q24_backfill_invalidates_worn_only_source(client):
    u = client.auth_for("q24")
    for i, day in enumerate(["2024-01-01", "2025-01-01", "2024-07-01"], 1):
        request = body(i)
        request["evidence"].update(local_day=day, water_id="lake", confirmed=["water_id"])
        if i == 3:
            request["origin"] = "BACKFILL"
        result = client.post(C, headers=u, json=request).json()
        drain(Session, "q24")
        if i == 2:
            choice = dict(op_id="wear", profile_revision=0, slot_key="C08")
            assert client.put(A + "/representative", headers=u, json=choice).status_code == 200
            drain(Session, "q24")
    group = client.get(A + "/groups/" + result["group_id"], headers=u).json()
    assert group["state"] == "SILENT" and group["representative_changed"]
    now = client.get(A + "/snapshot", headers=u).json()
    assert now["representative"] is None and now["profile_revision"] == 2
    assert all(r.get("code") != "C08" for r in now["records"])


def test_same_second_concurrent_and_expired_restore(client):
    from concurrent.futures import ThreadPoolExecutor

    u = client.auth_for("parallel")
    first = body(1, length_cm="1")
    second = body(2, length_cm="2")
    for p in (first, second):
        p["evidence"].update(
            precision="SECOND", local_day="2026-01-01", local_time="00:00:00", offset_min=480
        )
    with ThreadPoolExecutor(4) as pool:
        replies = list(
            pool.map(lambda p: client.post(C, headers=u, json=p), [first, second, first, second])
        )
    assert {r.status_code for r in replies} == {200}
    assert {r.json()["commit_seq"] for r in replies} == {1, 2}
    assert drain(Session, "parallel") == 2
    results = client.get(A + "/snapshot", headers=u).json()
    assert sorted(r["code"] for r in results["records"] if r["type"] == "event") == ["A01", "A02"]
    cid = replies[0].json()["catch_id"]
    assert client.delete(C + "/" + cid, headers=u).status_code == 204
    with Session.begin() as db:
        execute(db, "UPDATE fish_catches SET deleted_at=now()-interval '8 days' WHERE id=:cid", cid=cid)
    r = client.post(C + "/" + cid + "/restore", headers=u, json=dict(op_id="late", base_revision=2))
    assert r.status_code == 410 and r.json()["detail"] == "RESTORE_EXPIRED"


def test_E05_variant_owner_and_invalid_selection(client):
    u = client.auth_for("variants")
    for i, sp in enumerate(["grass_carp", "grass_carp", "mud_carp", "mud_carp"], 1):
        saved = client.post(C, headers=u, json=body(i, sp, length_cm=str(i), weight_kg=str(i))).json()
    drain(Session, "variants")
    choice = dict(slot_key="E05", op_id="wear", profile_revision=0)
    for invalid in [None, "neutral", "yellowcheek"]:
        assert (
            client.put(
                A + "/representative", headers=u, json=choice | dict(variant_key=invalid)
            ).status_code
            == 422
        )
    assert (
        client.put(
            A + "/representative", headers=u, json=choice | dict(variant_key="mud_carp")
        ).status_code
        == 200
    )
    assert client.delete(C + "/" + saved["catch_id"], headers=u).status_code == 204
    drain(Session, "variants")
    state = client.get(A + "/snapshot", headers=u).json()
    assert state["representative"] is None
    slot = next(v for v in state["records"] if v["type"] == "slot" and v["id"] == "E05")
    assert slot["variants"] == ["grass_carp"] and slot["count"] == 1


def test_reject_unverified_time_and_legacy_measure(client):
    u = client.auth_for("legacy")
    request = body(1)
    request.update(classifier_result={"weight_kg": 8, "length_cm": 250}, location="lake", story="city")
    assert client.post(C, headers=u, json=request).status_code == 200
    drain(Session, "legacy")
    before = client.get(A + "/snapshot", headers=u).json()
    assert not any(v.get("code") in {"B05", "B06", "C01", "C04"} for v in before["records"])
    with Session.begin() as db:
        fact = one(db, "SELECT data FROM ac.fact WHERE owner='legacy'").data
        assert fact["g"] is None and fact["cm"] is None and fact["city"] is None and fact["water"] is None


def test_profile_publication_one_batch_and_rebuild(client):
    u = client.auth_for("profile")
    client.post(C, headers=u, json=body(1))
    drain(Session, "profile")
    first = client.get(A + "/snapshot", headers=u).json()
    selection = dict(slot_key="A02/grass_carp", variant_key=None, op_id="wear", profile_revision=0)
    assert client.put(A + "/representative", headers=u, json=selection).status_code == 200
    drain(Session, "profile")
    batches = client.get(A + "/changes", headers=u, params={"cursor": first["cursor"]}).json()["batches"]
    assert len(batches) == 1
    assert {r["type"] for r in batches[0]["records"]} == {"profile", "group"}
    with Session.begin() as db:
        generation = begin_shadow(db, "profile")
    assert drain(Session, "profile", shadow=generation) == 2
    with Session.begin() as db:
        assert switch(db, "profile", generation)
    assert client.get(A + "/snapshot", headers=u).json()["representative"]["slot_key"] == "A02/grass_carp"
    clear = dict(slot_key=None, variant_key=None, op_id="clear", profile_revision=1)
    assert client.put(A + "/representative", headers=u, json=clear).json()["representative"] is None


def test_restore_empty_media_never_reactivates(client, monkeypatch):
    from app import catches_api as legacy
    from types import SimpleNamespace

    u = client.auth_for("empty")
    cid = client.post(C, headers=u, json=body(1)).json()["catch_id"]
    assert client.delete(C + "/" + cid, headers=u).status_code == 204
    monkeypatch.setattr(
        legacy,
        "_find_uploaded_blob",
        lambda user, uid: (
            None,
            SimpleNamespace(name=legacy._upload_object_name(user.id, uid, ".jpg"), size=0),
        ),
    )
    r = client.post(C + "/" + cid + "/restore", headers=u, json=dict(op_id="restore", base_revision=2))
    assert r.status_code == 410 and r.json()["detail"] == "MEDIA_UNAVAILABLE"
    assert client.get(C + "/" + cid, headers=u).status_code == 404


def test_reject_synthetic_epoch_from_numeric_day(client):
    u = client.auth_for("typed_day")
    p = body(1)
    p["evidence"]["local_day"] = 0
    assert client.post(C, headers=u, json=p).status_code == 422
