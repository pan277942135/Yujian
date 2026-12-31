"""Transactional storage for the opt-in PG15 laboratory only."""

import json
import os
import socket
from hashlib import sha256
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import text

from .engine import VERSION


def isolated(engine):
    # Reject non-local targets before establishing any database connection.
    url = engine.url
    return (
        os.getenv("AC_ISOLATED") == "1"
        and not os.getenv("CLOUD_SQL_CONNECTION_NAME")
        and url.drivername == "postgresql+psycopg"
        and url.host == "127.0.0.1"
        and url.port
        and url.database == "ac_lab"
        and not url.query
        and {name for _, name in socket.if_nameindex()} == {"lo"}
    )


def require_lab(db):
    if not isolated(db.get_bind()):
        raise RuntimeError("requires isolated ac_lab")
    directory = os.environ.get("AC_LAB_DIRECTORY")
    server = one(
        db,
        "SELECT current_setting('data_directory') AS dir, current_setting('server_version_num') AS version, current_setting('listen_addresses') AS bind",
    )
    if (
        not directory
        or directory != server.dir
        or not server.version.startswith("15")
        or server.bind != "127.0.0.1"
    ):
        raise RuntimeError("unexpected cluster")


def execute(db, sql, **params):
    return db.execute(text(sql), params)


def one(db, sql, **params):
    return execute(db, sql, **params).mappings().one_or_none()


def encode(body):
    return json.dumps(body, sort_keys=True, allow_nan=False, separators=(",", ":"))


def digest(body):
    return sha256(encode(body).encode()).hexdigest()


def install(db, *, apply=False):
    require_lab(db)
    from sqlalchemy import inspect

    inspector = inspect(db.connection())
    indexes = inspector.get_indexes("fish_catches")
    matching = [
        i for i in indexes if i["unique"] and i["column_names"] == ["user_id", "client_record_id"]
    ]
    if len(matching) != 1:
        raise RuntimeError("review client record uniqueness")
    if apply:
        db.connection().exec_driver_sql(Path(__file__).with_name("v1.sql").read_text())
        if one(db, "SELECT version FROM ac.version").version != 1:
            raise RuntimeError("unknown schema")
    return str(matching[0].get("dialect_options", {}).get("postgresql_where", "constraint"))


def lock(db, owner):
    require_lab(db)
    if not one(db, "SELECT id FROM users WHERE id=:owner FOR UPDATE", owner=owner):
        raise HTTPException(404, "NOT_FOUND")
    fresh = one(
        db,
        "INSERT INTO ac.archive(owner) VALUES (:owner) ON CONFLICT DO NOTHING RETURNING generation",
        owner=owner,
    )
    if fresh:
        execute(
            db,
            "INSERT INTO ac.generation(owner,generation,version,snapshot_seq,status) VALUES (:owner,:gen,:version,0,'ACTIVE')",
            owner=owner,
            gen=fresh.generation,
            version=VERSION,
        )
    return archive(db, owner)


def archive(db, owner):
    return one(db, "SELECT * FROM ac.archive WHERE owner=:owner FOR UPDATE", owner=owner)


def replay(db, owner, op_id, request_hash):
    if op_id:
        result = one(
            db, "SELECT * FROM ac.change WHERE owner=:owner AND op_id=:op", owner=owner, op=op_id
        )
        if result and result.digest != request_hash:
            raise HTTPException(409, "OP_PAYLOAD_CONFLICT")
        return result


def append(db, a, kind, request_hash, *, row=None, data=None, op_id=None, actor=None, extra=None):
    """Caller holds user, archive and target row locks. Never commit here."""
    seq = a.head + 1
    cid = row.id if row else None
    delta = extra or {}
    if row:
        db.flush()
        params = dict(
            owner=a.owner, cid=cid, seq=seq, data=encode(data), rev=data["revision"], first=data["seq"]
        )
        execute(
            db,
            """INSERT INTO ac.fact(owner,id,revision,first_seq,last_seq,data)
        VALUES(:owner,:cid,:rev,:first,:seq,CAST(:data AS jsonb))
        ON CONFLICT(owner,id) DO UPDATE SET revision=excluded.revision,last_seq=excluded.last_seq,data=excluded.data""",
            **params,
        )
        if row.client_record_id:
            execute(
                db,
                """INSERT INTO ac.identity VALUES(:owner,'client',:client,:cid) ON CONFLICT DO NOTHING""",
                client=row.client_record_id,
                **params,
            )
        delta = delta | {"fact": data}
    anchor = delta.get("anchor")
    if (
        execute(
            db,
            """UPDATE ac.archive SET head=:seq,first_day=coalesce(first_day,CAST(:anchor AS date)),
        privacy_seq=CASE WHEN :deleted THEN :seq ELSE privacy_seq END
        WHERE owner=:owner AND head=:head""",
            seq=seq,
            owner=a.owner,
            head=a.head,
            anchor=anchor,
            deleted=kind == "DELETE",
        ).rowcount
        != 1
    ):
        raise RuntimeError("stale archive")
    return one(
        db,
        """INSERT INTO ac.change(owner,seq,kind,id,op_id,digest,delta,actor)
        VALUES(:owner,:seq,:kind,:cid,:op,:digest,CAST(:delta AS jsonb),:actor) RETURNING *""",
        owner=a.owner,
        seq=seq,
        kind=kind,
        cid=cid,
        op=op_id,
        digest=request_hash,
        delta=encode(delta),
        actor=actor,
    )


def publish(db, owner, generation, seq, records):
    number = one(
        db,
        "UPDATE ac.archive SET result_seq=result_seq+1 WHERE owner=:owner RETURNING result_seq",
        owner=owner,
    ).result_seq
    execute(
        db,
        "INSERT INTO ac.result VALUES(:owner,:gen,:number,:seq,CAST(:body AS jsonb))",
        owner=owner,
        gen=generation,
        number=number,
        seq=seq,
        body=encode(records),
    )
