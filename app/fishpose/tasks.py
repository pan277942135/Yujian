"""Durable work lists. No compute is launched by import or application startup."""

import io, json, time, threading
from PIL import Image
from fastapi import HTTPException
from .storage import database, dump, readonly, enabled
from .geometry import require
from .domain import engine, uid, one, lookup, QUERY, public, check, revise, prediction


def batch(db, actor, body):
    ids = body.get("ids")
    mode = body.get("mode")
    name = body.get("name")
    require(
        type(ids) == list and 0 < len(ids) <= 60 and all(type(i) == str for i in ids),
        "请选择1至60项",
    )
    require(
        type(name) == str
        and 0 < len(name.strip()) <= 80
        and mode in ("review", "blind"),
        "请指定批次名和模式",
    )
    bid = uid()
    db.execute(
        "insert into fp_batch(id,name,mode,owner,seed) values(?,?,?,?,?)",
        (bid, name, mode, actor, uid()),
    )
    skipped = []
    seen = set()
    for i in ids:
        row = db.execute(
            QUERY + " and a.actor=? and i.id=? and a.revision=0 and b.mode='review'",
            (actor, i),
        ).fetchone()
        if not row or row["group_key"] in seen:
            skipped.append(dict(id=i, reason="不可用、已有进度或重复组"))
            continue
        seen.add(row["group_key"])
        db.execute(
            "update fp_assignment set batch=? where id=?", (bid, row["assignment_id"])
        )
    require(seen, "没有可分配的未审实例", 409)
    return dict(id=bid, accepted=len(seen), skipped=skipped)


def assign(db, actor, bid, body):
    import re

    b = one(db, "select * from fp_batch where id=? and owner=?", bid, actor)
    users = body.get("reviewers")
    require(
        isinstance(users, list)
        and len(users) == (2 if b["mode"] == "blind" else 1)
        and all(
            type(u) == str and re.fullmatch("[a-zA-Z0-9_-]{1,40}", u) for u in users
        )
        and len({u.lower() for u in users}) == len(users),
        "分配需要不同审核人",
    )
    rows = db.execute("select * from fp_assignment where batch=?", (bid,)).fetchall()
    require(
        all(r["revision"] == 0 for r in rows)
        and len({r["instance"] for r in rows}) == len(rows),
        "已开始或已分配",
        409,
    )
    for r in rows:
        db.execute("update fp_assignment set actor=? where id=?", (users[0], r["id"]))
        for other in users[1:]:
            db.execute(
                "insert into fp_assignment(id,batch,instance,actor) values(?,?,?,?)",
                (uid(), bid, r["instance"], other),
            )
    return dict(id=bid, accepted=len(rows), skipped=[])


def bulk(db, actor, body, key, undo=None):
    if undo:
        prior = one(
            db,
            "select * from fp_event where actor=? and action='bulk' and request=?",
            actor,
            undo,
        )
        items = [
            r for r in json.loads(prior["reply"])["results"] if r["status"] == "success"
        ]
    else:
        items = body.get("items")
    require(isinstance(items, list) and 0 < len(items) <= 24, "每次仅允许当前页1至24项")
    results = []
    for n, entry in enumerate(items):
        require(isinstance(entry, dict), "条目格式错误")
        aid = entry.get("assignment_id", "")
        result = dict(assignment_id=aid, id=entry.get("id", aid))
        db.execute("savepoint single_review")
        try:
            row = lookup(db, actor, aid)
            result["id"] = row["id"]
            if undo:
                require(
                    row["revision"] == entry["revision"] and not public(row)["stale"],
                    "已被更新，无法撤销",
                    409,
                )
                args = dict(
                    base_revision=row["revision"],
                    instance_version=row["instance_version"],
                    mask_version=row["mask_version"],
                    prediction_id=row["prediction_id"],
                    mode="three",
                    action="undo",
                    reason=undo,
                    points=[None] * 9,
                )
            else:
                item = check(row, entry)
                if item.get("solo"):
                    from .solo import validate

                    validate(item, entry)
                require(item["safe"], "仅允许安全、未编辑的三点方向")
                pts = [
                    dict(p, reviewed=True) for p in item["prediction"]["points"][:3]
                ] + [None] * 6
                args = dict(
                    entry,
                    points=pts,
                    mode="three",
                    action="submit",
                    reason="仅确认方向",
                )
            updated = revise(db, actor, aid, args, key, undo)
            result.update(revision=updated["revision"], status="success", reason="")
        except HTTPException as e:
            db.execute("rollback to single_review")
            result.update(
                status={409: "conflict", 422: "skipped"}.get(e.status_code, "failed"),
                reason=e.detail,
            )
        db.execute("release single_review")
        results.append(result)
    return dict(id=key, results=results)


def jobview(r):
    errors = json.loads(r["errors"])
    return dict(
        id=r["id"],
        batch_id=r["batch"],
        type=r["type"],
        status=r["state"],
        total=len(json.loads(r["todo"])) + r["done"] + len(errors),
        done=r["done"],
        failed=len(errors),
        errors=errors,
        elapsed=r["elapsed"],
    )


def job(db, actor, jid):
    return one(db, "select * from fp_job where id=? and actor=?", jid, actor)


def enqueue(db, actor, body):
    bid = body.get("batch_id")
    typ = body.get("type")
    require(typ in ("prepare", "prelabel"), "仅支持准备或预标")
    rows = db.execute(
        QUERY + " and a.actor=? and a.batch=? and b.mode='review' order by i.id",
        (actor, bid),
    ).fetchall()
    require(0 < len(rows) <= 60, "没有可执行的非盲标任务")
    require(
        not db.execute("select 1 from fp_job where state='running'").fetchone(),
        "当前有任务运行中",
        409,
    )
    todo = [
        dict(
            aid=r["assignment_id"],
            instance=r["id"],
            version=r["instance_version"],
            mask=r["mask_version"],
            build=engine.build_digest(),
        )
        for r in rows
    ]
    jid = uid()
    db.execute(
        "insert into fp_job(id,actor,batch,type,state,todo,done,errors,elapsed,started) values(?,?,?,?,'running',?,0,'[]',0,CURRENT_TIMESTAMP)",
        (jid, actor, bid, typ, dump(todo)),
    )
    return jobview(job(db, actor, jid))


def control(db, actor, jid, action):
    r = job(db, actor, jid)
    require(action in ("pause", "resume", "cancel", "retry"), "未知控制命令")
    require(
        r["state"]
        in {
            "pause": ["running"],
            "resume": ["paused", "running"],
            "cancel": ["paused", "running"],
            "retry": ["done"],
        }[action],
        "状态已更新",
        409,
    )
    if action == "retry":
        todo = [e["task"] for e in json.loads(r["errors"])]
        require(todo, "无失败任务")
        db.execute("update fp_job set todo=?,errors='[]' where id=?", (dump(todo), jid))
    state = {
        "pause": "paused",
        "resume": "running",
        "cancel": "cancelled",
        "retry": "running",
    }[action]
    db.execute("update fp_job set state=? where id=?", (state, jid))
    return jobview(job(db, actor, jid))


_worker = threading.Lock()


def run(actor, jid):
    with _worker:
        while enabled() and not readonly():
            with database() as db:
                r = job(db, actor, jid)
                if r["state"] != "running":
                    return
                todo = json.loads(r["todo"])
                t = todo.pop(0)
            start = time.monotonic()
            error = None
            result = None
            try:
                with database() as db:
                    row = lookup(db, actor, t["aid"])
                    require(
                        row["batch"] == r["batch"]
                        and row["batch_mode"] == "review"
                        and t["build"] == engine.build_digest()
                        and row["mask_version"] == t["mask"]
                        and row["instance_version"] == t["version"],
                        "STALE",
                        409,
                    )
                    image = one(
                        db, "select media from fp_source where id=?", row["source_id"]
                    )
                    Image.open(io.BytesIO(image["media"])).verify()
                    mask = one(
                        db,
                        "select data from fp_mask where instance=? and version=?",
                        row["id"],
                        t["mask"],
                    )
                if r["type"] == "prelabel" and (
                    not row["result"] or row["build"] != t["build"]
                ):
                    result = engine.predict(Image.open(io.BytesIO(mask["data"])))
            except (HTTPException, ValueError, OSError, RuntimeError) as e:
                error = (
                    "版本变化或无权限"
                    if isinstance(e, HTTPException)
                    else "分离或解码失败"
                    if not isinstance(e, RuntimeError)
                    else "推理运行时不可用"
                )
            duration = time.monotonic() - start
            with database(True) as db:
                now = job(db, actor, jid)
                if now["state"] != "running" or now["todo"] != r["todo"]:
                    return
                if result:
                    valid = db.execute(
                        QUERY
                        + " and a.id=? and a.actor=? and a.batch=? and b.mode=? and m.version=? and i.version=?",
                        (
                            t["aid"],
                            actor,
                            r["batch"],
                            "review",
                            t["mask"],
                            t["version"],
                        ),
                    ).fetchone()
                    if valid:
                        prediction(
                            db, t["instance"], t["version"], t["mask"], result, duration
                        )
                    else:
                        error = "版本变化"
                errors = json.loads(r["errors"])
                if error:
                    errors.append(dict(task=t, reason=error))
                db.execute(
                    "update fp_job set done=done+?,elapsed=elapsed+?,errors=?,todo=?,state=? where id=?",
                    (
                        int(not error),
                        duration,
                        dump(errors),
                        dump(todo),
                        "running" if todo else "done",
                        jid,
                    ),
                )
