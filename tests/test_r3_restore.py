import base64
import gzip

import google_crc32c
import pytest

from scripts.gcp_r3 import data, objects, restore
from scripts.gcp_r3.run import Session, preflight


def test_old_account_and_wrong_database_refused(tmp_path):
    for invalid in (preflight.OLD, "", "571785698442", "--project=bad"):
        with pytest.raises(ValueError):
            Session(invalid, tmp_path)


def test_gzip_and_dangerous_sql(tmp_path):
    source = tmp_path / "source"
    out = tmp_path / "sql"
    source.write_bytes(gzip.compress(b"-- PostgreSQL\nCREATE TRIGGER blocked;"))
    with pytest.raises(ValueError):
        restore.expand(source, out)
    source.write_bytes(gzip.compress(b"-- PostgreSQL\n")[:-5])
    with pytest.raises(EOFError):
        restore.expand(source, out)
    source.write_bytes(b"-- PostgreSQL\n\\connect production\n")
    with pytest.raises(ValueError):
        restore.expand(source, out)


def test_download_resume_crc(tmp_path):
    chunk = b"PGDMP-data"

    class Blob:
        def download_as_bytes(self, **kw):
            assert (
                kw["if_generation_match"] == 13 and kw["start"] == 4 and kw["end"] == 9
            )
            return chunk[4:]

    path = tmp_path / "backup-13"
    path.write_bytes(chunk[:4])
    crc = base64.b64encode(google_crc32c.Checksum(chunk).digest()).decode()
    assert (
        objects.download(Blob(), [13, len(chunk), crc], tmp_path).read_bytes() == chunk
    )
    with pytest.raises(ValueError):
        objects.download(Blob(), [13, len(chunk), "bad"], tmp_path)


def test_copy_once_conflict_never_overwritten(tmp_path):
    key = "user_avatars/synthetic/a"

    class Blob:
        name = key
        generation = 1
        size = 8
        crc32c = "abc"
        calls = 0

        def rewrite(self, src, **kw):
            self.calls += 1
            assert (
                kw["if_generation_match"] == 0 and kw["if_source_generation_match"] == 1
            )
            if not kw["token"]:
                return "continuation", 4, 8
            assert kw["token"] == "continuation"
            target.exists = True
            return None, 8, 8

        def reload(self):
            pass

    class Bucket:
        def __init__(self, exists):
            self.exists = exists
            self.obj = Blob()

        def list_blobs(self, prefix, **kw):
            return [self.obj] if key.startswith(prefix) else []

        def get_blob(self, k):
            return self.obj if self.exists else None

        def blob(self, k):
            return self.obj

    source, target = Bucket(True), Bucket(False)
    rows, totals = objects.inventory(source, [key])
    for i in range(2):
        objects.transfer(source, target, rows, totals, tmp_path)
    assert target.obj.calls == 2 and totals["user_avatars"]["skipped"] == 1
    target.obj.crc32c = "changed"
    with pytest.raises(ValueError):
        objects.transfer(source, target, rows, totals, tmp_path)
    assert target.obj.calls == 2


def test_cross_user_keys_are_not_copied():
    from collections import Counter

    refs = set()
    issues = Counter()
    data.project(
        "fish_catches",
        dict(
            id="one",
            user_id="a",
            image_object_name="user_catches/b/upload",
            bside_result_object_name=None,
            bside_status="NONE",
        ),
        "target",
        refs,
        issues,
    )
    assert not refs and issues["unresolved_fish_catches"] == 1
    assert data.object_key("gs://other/user_catches/a/file") is None
    assert not data.object_key("datasets/fish")


def test_historical_restore_and_atomic_import(tmp_path):
    """Use only a synthetic historical schema in a separate, randomly named database."""
    import os
    import secrets
    from sqlalchemy import create_engine, text
    from app.db import engine

    if not os.getenv("R3_TEST_IMAGE") or os.getenv("R3_ISOLATED_TEST") != "1":
        pytest.skip("requires PG15 and a Docker image")
    source = tmp_path / "local.gz"
    with gzip.open(source, "wb") as stream:
        stream.write(b"""-- PostgreSQL test
CREATE TABLE users(id varchar(36) primary key, username varchar(64) unique, nickname varchar(64), password_hash varchar(255), avatar_url text, created_at timestamptz, updated_at timestamptz);
ALTER TABLE public.users OWNER TO legacy;
COPY public.users (id,username,nickname,password_hash,created_at,updated_at) FROM stdin;
u1\tdemo\tsynthetic\trequires_reset\t2026-01-01 00:00:00+00\t2026-01-01 00:00:00+00
\\.
""")
    report = restore.restore(
        tmp_path, source, os.environ["R3_TEST_IMAGE"], "demo-r3-media"
    )
    assert (
        report["counts"]["users"] == 1
        and report["issues"]["password_reset_required"] == 1
    )
    name = "r3_fixture_" + secrets.token_hex(5)
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.exec_driver_sql("CREATE DATABASE " + name)
    target = create_engine(engine.url.set(database=name))
    file = tmp_path / "history.jsonl"
    with pytest.raises(ValueError):
        data.load(target, file, "fixture", dict(report["counts"], users=2))
    for i in range(2):
        data.load(target, file, "fixture", report["counts"])
    with target.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM users WHERE disabled")) == 1
        assert (
            conn.scalar(
                text("SELECT count(*) FROM r3_source_map WHERE source_system='gcp_pg'")
            )
            == 1
        )
    target.dispose()


def test_migration_scope_is_independent_of_recognition_imports():
    from app.presence import FishPresenceResult

    selected = {t.name for t in data.tables()}
    assert len(selected) == 25
    assert "fish_asset" not in selected
    assert FishPresenceResult.__tablename__ not in selected
    assert all(
        fk.column.table.name in selected for t in data.tables() for fk in t.foreign_keys
    )
