"""Private single-instance development queue. Never creates human revisions."""

import os, time, threading
from pathlib import Path
from PIL import Image
from . import source_adapter, engine, identity_provider, storage, solo
from .domain import uid, png, prediction, one, QUERY
from .geometry import require
from .storage import database, dump, sha

LEASE = 180


def key(r):
    files = [
        Path(__file__),
        Path(__file__).with_name("android.py"),
        Path(__file__).with_name("android_worker.py"),
        Path(__file__).with_name("android_contour.py"),
        Path(__file__).parent / "kernel/android_float.js",
    ]
    return sha(
        dump(
            [
                solo.POLICY,
                r["version"],
                r["bbox"],
                r["id"],
                engine.build_digest(),
                [sha(p.read_bytes()) for p in files if p.exists()],
                os.getenv("FISHPOSE_MAGIC_MANIFEST_SHA256"),
                "v2-int8-768",
                [1, 1, 0.28, 0.21],
            ]
        ).encode()
    )


def original(db, row):
    g = one(db, "select ref,version from fp_grant where source=?", row["source_id"])
    for r in source_adapter.authorized(row["actor"]):
        if r["id"] == g["ref"] and r["version"] == g["version"]:
            return source_adapter.image(r)
    raise PermissionError("stale")


def reconcile():
    require(solo.real() and not storage.readonly(), "只读", 403)
    actor = identity_provider.account()["subject"]
    records = source_adapter.authorized(actor)
    require(
        len(records) <= 20 and len({r["group_key"] for r in records}) == len(records),
        "候选重复",
    )
    with database(True, internal=True) as db:
        db.execute(
            "insert or ignore into fp_snapshot(id,mode) values('pilot','approved_readonly')"
        )
        db.execute(
            "insert or ignore into fp_batch(id,name,mode,owner,seed) values('pilot','本人开发审核','review',?,'solo_r31_v1')",
            (actor,),
        )
        require(
            db.execute("select owner from fp_batch where id='pilot'").fetchone()[0]
            == actor,
            "需独立个人专库",
            403,
        )
        valid = set()
        for r in records:
            k = key(r)
            found = db.execute(
                "select source from fp_grant where ref=? and version=?",
                (r["id"], r["version"]),
            ).fetchone()
            if found:
                # Recover after an unavailable projection. Never replace human work.
                db.execute(
                    """update fp_work set state='queued',task=?,attempt=0,lease=null
                    where instance in (select i.id from fp_instance i join fp_assignment a on a.instance=i.id
                      where i.source=? and a.revision=0 and not exists(select 1 from fp_mask m where m.instance=i.id))
                    and (state='stale' or task!=?)""",
                    (k, found[0], k),
                )
                valid.add(found[0])
                continue
            source, i, aid = uid(), uid(), uid()
            db.execute(
                """insert into fp_source(id,snapshot,group_key,split,species,scene,permission,width,height)
            values(?,'pilot',?,'train',?,?,'pose',?,?)""",
                (
                    source,
                    r["group_key"],
                    r["species"],
                    r["scene"],
                    r["width"],
                    r["height"],
                ),
            )
            db.execute(
                "insert into fp_grant(source,ref,version) values(?,?,?)",
                (source, r["id"], r["version"]),
            )
            db.execute(
                "insert into fp_instance(id,source,bbox,version,edge,multi,target) values(?,?,?,1,?,?,'primary')",
                (i, source, dump(r["bbox"]), r["edge"], r["multi"]),
            )
            db.execute(
                "insert into fp_assignment(id,batch,instance,actor) values(?,'pilot',?,?)",
                (aid, i, actor),
            )
            db.execute(
                "insert into fp_work(instance,task,state,updated) values(?,?,'queued',?)",
                (i, k, time.time()),
            )
            valid.add(source)
        for g in db.execute("select source from fp_grant"):
            if g[0] not in valid:
                db.execute(
                    "update fp_work set state='stale',lease=null where instance in (select id from fp_instance where source=?) and state in ('queued','running')",
                    (g[0],),
                )
    return records


def retry(db, actor, i):
    row = one(db, QUERY + " and a.actor=? and i.id=?", actor, i)
    require(not row["revision"] and not row["mask_version"], "人工版本受保护", 409)
    require(
        db.execute(
            "update fp_work set state='queued',attempt=0 where instance=? and state in ('failed','stale')",
            (i,),
        ).rowcount,
        "只可重试失败项",
        409,
    )
    return dict(status="queued", assignment_id=row["assignment_id"])


def pulse(i, lease, stop):
    while not stop.wait(30):
        with database(True, internal=True) as db:
            if not db.execute(
                "update fp_work set until=? where instance=? and lease=? and state='running' and until>?",
                (time.time() + LEASE, i, lease, time.time()),
            ).rowcount:
                return


def step():
    records = {key(r): r for r in reconcile()}
    now = time.time()
    with database(True, internal=True) as db:
        db.execute(
            "update fp_work set state=case when attempt>=3 then 'failed' else 'queued' end,lease=null where state='running' and until<?",
            (now,),
        )
        w = db.execute(
            "select * from fp_work where state='queued' order by rowid limit 1"
        ).fetchone()
        if not w:
            return False
        i, lease = w["instance"], uid()
        r = records.get(w["task"])
        if not r:
            db.execute("update fp_work set state='stale' where instance=?", (i,))
            return True
        db.execute(
            "update fp_work set state='running',lease=?,until=?,attempt=attempt+1 where instance=?",
            (lease, now + LEASE, i),
        )
    stop = threading.Event()
    threading.Thread(target=pulse, args=(i, lease, stop), daemon=True).start()
    result = None
    evidence = {"policy": solo.POLICY, "task": w["task"]}
    reason = "IMAGE_UNAVAILABLE"
    started = time.monotonic()
    try:
        image = source_adapter.image(r)
        evidence["image_ms"] = round(1000 * (time.monotonic() - started))
        reason = "BLOCKED_ASSET"
        from .android import segment

        raw, details = segment(image, r)
        evidence["segmentation"] = details
        reason = "INVALID_MASK"
        require(
            raw.mode == "RGBA"
            and raw.size == image.size
            and raw.getchannel("A").getbbox(),
            "无效分离",
        )
        work, frame = engine.work_image(image)
        work.putalpha(raw.getchannel("A").resize(work.size, Image.Resampling.NEAREST))
        evidence["frame"] = frame
        reason = "POSE_UNAVAILABLE"
        pose_start = time.monotonic()
        result = engine.predict(work)
        evidence["pose_ms"] = round(1000 * (time.monotonic() - pose_start))
        media, thumb = png(raw), png(raw, True)
        dump(evidence)
        reason = None
    except Exception as exc:
        if hasattr(exc, "evidence"):
            evidence["rejection"] = exc.evidence
            reason = "QUALITY_REJECTED"
        result = None
    finally:
        stop.set()
    elapsed = time.monotonic() - started
    if storage.readonly():
        return False
    with database(True) as db:
        row = db.execute(
            QUERY + " and i.id=? and a.actor=?", (i, r["_subject"])
        ).fetchone()
        if not db.execute(
            "select 1 from fp_work where instance=? and lease=? and until>? and state='running'",
            (i, lease, time.time()),
        ).fetchone():
            return True
        if not row or row["revision"] or row["mask_version"] or key(r) != w["task"]:
            state = "stale"
        elif result:
            origin = "magictouch" if details.get("safe") is True else "diagnostic"
            if (
                details.get("quality") == "UNSCORED"
                and details.get("geometryPassed") is True
                and details.get("risks") == []
            ):
                origin = "confirmed_box"
            db.execute(
                "insert into fp_mask(instance,version,actor,strokes,data,thumb,origin) values(?,1,'worker','[]',?,?,?)",
                (i, media, thumb, origin),
            )
            prediction(db, i, 1, 1, result, elapsed)
            state = "done"
        else:
            state = "failed"
        evidence["total_ms"] = round(elapsed * 1000)
        db.execute(
            "update fp_work set state=?,reason=?,receipt=?,updated=?,lease=null where instance=?",
            (state, reason, dump(evidence), time.time(), i),
        )
    return True


def serve():
    while True:
        try:
            if step():
                continue
        except Exception:
            print("Pilot access or worker unavailable", flush=True)
        time.sleep(60)
