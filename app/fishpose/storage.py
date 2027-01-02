"""Dedicated offline SQLite store. No connection or migration on import."""

import argparse
import json
import hashlib
import os
import sqlite3
from pathlib import Path
from contextlib import contextmanager, closing
from sqlalchemy.engine import make_url

V2 = """
CREATE TABLE fp_grant(source TEXT PRIMARY KEY REFERENCES fp_source,ref TEXT,version TEXT,UNIQUE(ref,version));
CREATE TABLE fp_work(instance TEXT PRIMARY KEY REFERENCES fp_instance,task TEXT UNIQUE,state TEXT,lease TEXT,until REAL,attempt INTEGER DEFAULT 0,reason TEXT,receipt TEXT,updated REAL);
CREATE TABLE fp_mode(mode TEXT PRIMARY KEY);
"""
APP_ID = 0x46504B31
SCHEMA = """
CREATE TABLE fp_snapshot (id TEXT PRIMARY KEY, mode TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE fp_source (id TEXT PRIMARY KEY, snapshot REFERENCES fp_snapshot, group_key TEXT, split TEXT,
 species TEXT, scene TEXT, permission TEXT, withdrawn INT DEFAULT 0, width INT, height INT, media BLOB, thumb BLOB);
CREATE TABLE fp_instance (id TEXT PRIMARY KEY, source REFERENCES fp_source, bbox TEXT, version INT, edge INT, multi INT, target TEXT);
CREATE TABLE fp_mask (instance REFERENCES fp_instance, version INT, parent INT, actor TEXT, strokes TEXT, data BLOB, thumb BLOB, origin TEXT, PRIMARY KEY(instance,version));
CREATE TABLE fp_prediction (id TEXT PRIMARY KEY, instance REFERENCES fp_instance, version INT, mask INT, build TEXT, result TEXT, elapsed REAL, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE fp_batch (id TEXT PRIMARY KEY, name TEXT, mode TEXT, owner TEXT, seed TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE fp_assignment (id TEXT PRIMARY KEY, batch REFERENCES fp_batch, instance REFERENCES fp_instance, actor TEXT, revision INT DEFAULT 0, status TEXT DEFAULT 'pending', lease TEXT, UNIQUE(batch,instance,actor));
CREATE TABLE fp_revision (assignment REFERENCES fp_assignment, rev INT, instance_version INT, mask INT, prediction TEXT, status TEXT, data TEXT, actor TEXT, reason TEXT, request TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(assignment,rev));
CREATE TABLE fp_event (id INTEGER PRIMARY KEY, actor TEXT, request TEXT, action TEXT, digest TEXT, reply TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(actor,request));
CREATE TABLE fp_job (id TEXT PRIMARY KEY, actor TEXT, batch REFERENCES fp_batch, type TEXT, state TEXT, todo TEXT, done INT, errors TEXT, elapsed REAL, started TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE fp_case (batch TEXT, instance TEXT, state TEXT, diffs TEXT, chosen TEXT, revision INT, judge TEXT, reason TEXT, PRIMARY KEY(batch,instance));
CREATE TABLE fp_dataset (id TEXT PRIMARY KEY,name TEXT UNIQUE,kind TEXT,actor TEXT,digest TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE fp_member (dataset REFERENCES fp_dataset, instance TEXT, assignment TEXT, revision INT, record TEXT, PRIMARY KEY(dataset,instance));
CREATE TABLE fp_export (id TEXT PRIMARY KEY, dataset REFERENCES fp_dataset, actor TEXT, format TEXT, digest TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX fp_pred_idx ON fp_prediction(instance, version, mask);
"""


def dump(o):
    return json.dumps(
        o, ensure_ascii=False, allow_nan=False, separators=(",", ":"), sort_keys=True
    )


def sha(b):
    return hashlib.sha256(b).hexdigest()


def enabled():
    return os.getenv("FISHPOSE_ENABLED") == "1"


def readonly():
    return os.getenv("FISHPOSE_READONLY") != "0"


def target():
    cfg = make_url(os.getenv("FISHPOSE_DB_URL", "sqlite://"))
    if cfg.drivername != "sqlite" or not cfg.database or cfg.query:
        raise ValueError("仅支持独立本地姿态库")
    p = Path(cfg.database)
    if (
        not p.is_absolute()
        or p.name != "fishpose.sqlite3"
        or p.resolve() != p
        or p.is_symlink()
        or (p.exists() and p.stat().st_nlink != 1)
    ):
        raise ValueError("姿态库路径不安全")
    old = make_url(os.getenv("REGISTRY_DB_URL", "sqlite://"))
    if old.get_backend_name() == "sqlite" and old.database:
        q = Path(old.database.removeprefix("file:")).resolve()
        if p == q or (p.exists() and q.exists() and p.samefile(q)):
            raise ValueError("禁止连接旧库")
    return p


@contextmanager
def database(write=False, *, internal=False):
    p = target()
    real = os.getenv("FISHPOSE_SOURCE_MODE") == "approved_readonly"
    grants = set()
    if real and not internal:
        from .identity_provider import account
        from .source_adapter import authorized

        subject = account()["subject"]
        grants = {(r["id"], r["version"], subject) for r in authorized(subject)}
    with closing(
        sqlite3.connect(
            p.as_uri() + ("?mode=rw" if write else "?mode=ro"), uri=True, timeout=5
        )
    ) as db:
        if (
            db.execute("PRAGMA application_id").fetchone()[0] != APP_ID
            or db.execute("PRAGMA user_version").fetchone()[0] != 2
        ):
            raise ValueError("未迁移")
        if db.execute("select mode from fp_mode").fetchone()[0] != (
            "approved_readonly" if real else "fixture"
        ):
            raise ValueError("来源与专库不匹配")
        db.create_function("fp_real", 0, lambda: int(real))
        db.create_function("fp_allowed", 3, lambda *args: int(args in grants))
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db


def migrate():
    p = target()
    if p.exists():
        with closing(sqlite3.connect(p)) as db:
            if db.execute("pragma application_id").fetchone()[0] != APP_ID:
                raise ValueError("不是姿态专库")
            if db.execute("pragma user_version").fetchone()[0] == 1:
                if os.getenv("FISHPOSE_SOURCE_MODE") == "approved_readonly":
                    raise ValueError("真实模式需要新专库")
                db.executescript(
                    "BEGIN IMMEDIATE;"
                    + V2
                    + "INSERT INTO fp_mode(mode) VALUES('fixture'); PRAGMA user_version=2; COMMIT;"
                )
        with database(internal=True):
            return
    p.touch(mode=0o600, exist_ok=False)
    with closing(sqlite3.connect(p)) as db:
        db.executescript(
            f"BEGIN; PRAGMA application_id={APP_ID}; PRAGMA user_version=2;"
            + SCHEMA
            + V2
            + (
                "INSERT INTO fp_mode(mode) VALUES('approved_readonly');"
                if os.getenv("FISHPOSE_SOURCE_MODE") == "approved_readonly"
                else "INSERT INTO fp_mode(mode) VALUES('fixture');"
            )
            + "COMMIT;"
        )


def maintenance(action):
    p = target()
    if action == "upgrade":
        return migrate()
    if action == "restore":
        if p.exists():
            raise ValueError("恢复前需先停机并归档当前库")
        p.with_suffix(".offline").rename(p)
        with database(internal=True) as db:
            assert db.execute("pragma integrity_check").fetchone()[0] == "ok"
        return
    backup = p.with_suffix(".backup")
    with database(internal=True) as db:
        backup.touch(mode=0o600, exist_ok=False)
        with closing(sqlite3.connect(backup)) as other:
            db.backup(other)
    if p.with_suffix(".offline").exists():
        raise ValueError("已有离线归档")
    p.rename(p.with_suffix(".offline"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["upgrade", "offline", "restore"])
    parser.add_argument("--isolated", required=True, action="store_true")
    maintenance(parser.parse_args().action)
