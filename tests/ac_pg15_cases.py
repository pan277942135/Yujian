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
