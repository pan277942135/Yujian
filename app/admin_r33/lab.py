"""Synthetic PG15 lab only. Deliberately absent from the Web image."""

import hashlib, io, json, re
from PIL import Image, ImageOps
from sqlalchemy import text

ROLES = "COVER_HERO HERO IDENTIFICATION ECO GEAR SKILL".split()
ACTIONS = dict(
    upload="editor",
    submit="editor",
    review="reviewer",
    publish="publisher",
    restore="publisher",
)


class Conflict(Exception):
    pass


def require(value):
    if not value:
        raise Conflict()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def normalize(raw, mime):
    require(0 < len(raw) <= 10485760)
    with Image.open(io.BytesIO(raw), formats=["JPEG", "PNG", "WEBP"]) as im:
        require(
            im.width * im.height <= 24000000
            and im.n_frames == 1
            and Image.MIME[im.format] == mime
        )
        im.load()
        clean = ImageOps.exif_transpose(im).convert("RGBA")
        clean.info.clear()
        output = io.BytesIO()
        clean.save(output, "WEBP", lossless=True)
        return output.getvalue()


class Lab:
    def __init__(self, engine, bucket, actors):
        self.engine, self.bucket, self.actors = engine, bucket, actors
        require(engine.url.database == "r33_lab" and engine.url.host == "127.0.0.1")
        with engine.begin() as c:
            for ddl in [
                "create table slots(slot text primary key, active text, content text not null)",
                "create table versions(id text primary key,slot text references slots,editor text, reviewer text, state text,raw_hash text,sha text,generation bigint,content text)",
                "create unique index single_active on versions(slot) where state='ACTIVE'",
                "create table operations(k text primary key,request_id text unique,actor text,action text,reason text,signature text,prior text,target text,result text)",
            ]:
                c.exec_driver_sql(ddl)

    def execute(self, actor, key, body, raw=b"", verified=False, readback=None):
        action = body["action"]
        require(self.actors.get(actor) == ACTIONS[action] and body["reason"].strip())
        require(
            key
            and body["request_id"]
            and re.fullmatch("[a-z0-9_]+", body["species_id"])
            and body["role"] in ROLES
        )
        slot = body["species_id"] + "/" + body["role"]
        target = body["target"]
        require(target and len(target) < 100)
        signature = digest(
            json.dumps([actor, body, digest(raw)], sort_keys=True).encode()
        )
        publishing = action in ("publish", "restore")
        with self.engine.begin() as c:

            def run(sql, **params):
                return c.execute(text(sql), params)

            run("select pg_advisory_xact_lock(hashtext(:key))", key=key)
            old = (
                run(
                    "select * from operations where k=:k or request_id=:rid",
                    k=key,
                    rid=body["request_id"],
                )
                .mappings()
                .first()
            )
            if old:
                require(old["signature"] == signature and old["k"] == key)
                return old["result"]
            current = (
                run("select * from slots where slot=:s for update", s=slot)
                .mappings()
                .one()
            )
            require(current["active"] == body["expected_active_version"])
            if action == "upload":
                require(
                    not run("select id from versions where id=:id", id=target).first()
                )
                clean = normalize(raw, body["mime"])
                sha = digest(clean)
                generation = self.bucket.create((slot, sha), clean)
                run(
                    "insert into versions values(:id,:s,:actor,null,'DRAFT',:raw,:sha,:gen,:content)",
                    id=target,
                    s=slot,
                    actor=actor,
                    raw=digest(raw),
                    sha=sha,
                    gen=generation,
                    content=current["content"],
                )
                result = "DRAFT"
            else:
                v = (
                    run(
                        "select * from versions where id=:id and slot=:s for update",
                        id=target,
                        s=slot,
                    )
                    .mappings()
                    .first()
                )
                require(v and v["content"] == current["content"])
                if action == "submit":
                    require(v["editor"] == actor and v["state"] == "DRAFT")
                    result = "PENDING"
                elif action == "review":
                    require(
                        v["editor"] != actor
                        and v["state"] == "PENDING"
                        and type(body["approve"]) is bool
                    )
                    run(
                        "update versions set reviewer=:r where id=:id",
                        r=actor,
                        id=target,
                    )
                    result = "APPROVED" if body["approve"] else "REJECTED"
                else:
                    require(
                        verified
                        and actor not in (v["editor"], v["reviewer"])
                        and v["reviewer"]
                        and v["reviewer"] != v["editor"]
                    )
                    require(
                        v["state"]
                        == ("ARCHIVED" if action == "restore" else "APPROVED")
                    )
                    require(
                        digest(self.bucket.read((slot, v["sha"]), v["generation"]))
                        == v["sha"]
                    )
                    if current["active"]:
                        require(
                            run(
                                "update versions set state='ARCHIVED' where slot=:s and id=:id and state='ACTIVE'",
                                s=slot,
                                id=current["active"],
                            ).rowcount
                            == 1
                        )
                    run("update slots set active=:id where slot=:s", id=target, s=slot)
                    result = "ACTIVE"
                run(
                    "update versions set state=:state where id=:id",
                    id=target,
                    state=result,
                )
            run(
                "insert into operations values(:k,:rid,:actor,:action,:reason,:sig,:prior,:target,:result)",
                k=key,
                rid=body["request_id"],
                actor=actor,
                action=action,
                reason=body["reason"],
                sig=signature,
                prior=current["active"],
                target=target,
                result="COMMITTED" if publishing else result,
            )
        if publishing:
            try:
                with self.engine.connect() as c:
                    require(
                        c.execute(
                            text("select active from slots where slot=:s"), dict(s=slot)
                        ).scalar()
                        == target
                    )
                if readback:
                    require(readback())
            except Exception:
                result = "FAILED_AFTER_COMMIT"
            with self.engine.begin() as c:
                c.execute(
                    text("update operations set result=:r where k=:k"),
                    dict(r=result, k=key),
                )
        return result
