"""Legacy-only endpoints. The console guard runs before this router."""

import hmac, json, os, re, sqlite3, time
from collections import Counter
from fastapi import APIRouter, Request, HTTPException, BackgroundTasks
from fastapi.responses import Response, JSONResponse
from starlette.concurrency import run_in_threadpool
from . import storage as store, datasets, tasks
from .domain import QUERY, one, lookup, public, revise, mask_edit
from .geometry import require
from app.secure import _configured_key, _cookie_value, COOKIE_NAME

router = APIRouter()
ROOT = "/legacy/fishpose"
API = "/api" + ROOT
PRIVATE = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


def identity(request):
    require(store.enabled(), "未开放", 404)
    key = _configured_key()
    require(
        key
        and hmac.compare_digest(
            request.cookies.get(COOKIE_NAME, "").encode(), _cookie_value(key).encode()
        ),
        "请先登录控制台",
        401,
    )
    require(
        os.getenv("FISHPOSE_SOURCE_MODE", "fixture") == "fixture"
        and os.getenv("FISHPOSE_ISOLATED") == "1",
        "缺少独立身份、实时只读资格或用途授权，真实来源已隔离",
        403,
    )
    actor = os.getenv("FISHPOSE_ACTOR", "local")
    role = os.getenv("FISHPOSE_ROLE", "observer")
    require(
        re.fullmatch("[a-zA-Z0-9_-]{1,40}", actor)
        and role in ("observer", "reviewer", "judge", "admin"),
        "无可用审核身份",
        403,
    )
    return (
        actor,
        role,
        hmac.digest(
            key.encode(), ("fishpose:" + actor + ":" + role).encode(), "sha256"
        ).hex(),
    )


@router.get(ROOT)
@router.get(ROOT + "/{page}")
@router.get(ROOT + "/review/{instance}")
def page(request: Request, page: str = "overview", instance: str | None = None):
    identity(request)
    require(
        page
        in (
            "overview",
            "samples",
            "prelabel",
            "review",
            "datasets",
            "training",
            "compare",
            "cases",
        ),
        "无此页面",
        404,
    )
    from app.main import templates

    return templates.TemplateResponse(
        request=request, name="fishpose/index.html", context={}, headers=PRIVATE
    )


def available(db, actor, role, cases=False):
    where = " and a.actor=?"
    sql = QUERY + where + " order by i.id"
    rows = [public(r) for r in db.execute(sql, (actor,))]
    if cases and role in ("admin", "judge"):
        seen = {r["id"] for r in rows}
        for row in db.execute(QUERY + " and c.state is not null"):
            if row["id"] not in seen:
                rows.append(public(row))
                seen.add(row["id"])
    return rows


def matches(i, status):
    return (
        not status
        or status in ("all", "instances", "sources", "groups")
        or status == i["status"]
        or {
            "attention": not i["safe"],
            "safe": i["safe"],
            "complete": i["complete"],
            "reviewed": i["status"]
            in ("direction_reviewed", "six_reviewed", "adjudicated"),
            "failed": not i["blind"] and not i["prediction"],
            "predictions": bool(i["prediction"]),
        }.get(status, False)
    )


def summary(db, actor, role, csrf):
    items = available(db, actor, role, True)
    counts = {
        k: sum(matches(i, k) for i in items)
        for k in "instances predictions failed pending draft direction_reviewed six_reviewed complete partial hold excluded disputed adjudicated stale safe attention reviewed".split()
    }
    counts.update(
        sources=len({i["id"] for i in items}),
        groups=len({i["group_key"] for i in items}),
    )
    batches = [
        dict(r)
        for r in db.execute(
            "select b.id,b.name,b.mode,count(distinct a.instance) count from fp_batch b join fp_assignment a on b.id=a.batch where b.owner=? or a.actor=? group by b.id order by b.rowid desc",
            (actor, actor),
        )
    ]
    jobs = [
        tasks.jobview(r)
        for r in db.execute(
            "select * from fp_job where actor=? order by rowid desc limit 30", (actor,)
        )
    ]
    history = [
        dict(r)
        for r in db.execute(
            "select d.*,count(m.instance) count from fp_dataset d join fp_member m on m.dataset=d.id where d.actor=? group by d.id order by d.rowid desc",
            (actor,),
        )
    ]
    counts["frozen"] = len(history)
    return dict(
        actor=actor,
        role=role,
        readonly=store.readonly() or role == "observer",
        source_mode="fixture",
        snapshot="synthetic-v1",
        counts=counts,
        species=Counter(i["species"] for i in items),
        scenes=sorted({i["scene"] for i in items}),
        batches=batches,
        csrf=csrf,
        jobs=jobs,
        datasets=history,
    )


def page_signature(actor, page, assignment):
    msg = store.dump(["bulk", actor, page, assignment]).encode()
    return hmac.digest(_configured_key().encode(), msg, "sha256").hex()


def read(db, who, path, q):
    actor, role, csrf = who
    if path == "summary":
        return summary(db, *who)
    kind, _, id = path.partition("/")
    if kind == "media":
        row = one(
            db,
            QUERY + " and a.id=? and (a.actor=? or (c.state is not null and ?))",
            id,
            actor,
            int(role in ("admin", "judge")),
        )
        var = q.get("variant", "media")
        require(var in ("media", "thumb", "mask", "mask_thumb"), "未知媒体")
        if var.startswith("mask"):
            require(not public(row)["blind"], "盲标不提供蒙版", 403)
            col = "data" if var == "mask" else "thumb"
            data = one(
                db,
                f"select {col} from fp_mask where instance=? and version=?",
                row["id"],
                q.get("version", row["mask_version"]),
            )[col]
        else:
            data = one(db, f"select {var} from fp_source where id=?", row["source_id"])[
                var
            ]
        return Response(data, media_type="image/png", headers=PRIVATE)
    if kind == "jobs":
        return tasks.jobview(tasks.job(db, actor, id))
    if kind == "exports":
        require(role == "admin", "仅管理员", 403)
        exp = one(db, "select * from fp_export where id=? and actor=?", id, actor)
        datasets.records(db, actor, exp["dataset"])
        data = (store.target().parent / "exports" / exp["id"]).read_bytes()
        require(store.sha(data) == exp["digest"], "文件校验失败", 409)
        ext = {"jsonl": "jsonl", "csv": "csv", "coco": "json"}[exp["format"]]
        return Response(
            data,
            media_type="application/octet-stream",
            headers={
                **PRIVATE,
                "Content-Disposition": f'attachment; filename="fishpose-synthetic-{id}.{ext}"',
            },
        )
    if kind == "history":
        result = []
        for r in db.execute(
            QUERY + " and i.id=? and (a.actor=? or (c.state is not null and ?))",
            (id, actor, int(role in ("admin", "judge"))),
        ):
            for x in db.execute(
                "select * from fp_revision where assignment=? order by rev desc",
                (r["assignment_id"],),
            ):
                result.append(
                    dict(
                        actor=x["actor"],
                        assignment_id=x["assignment"],
                        revision=x["rev"],
                        status=x["status"],
                        reason=x["reason"],
                        created=x["created"],
                        mask_version=x["mask"],
                        **json.loads(x["data"]),
                    )
                )
        return dict(items=result)
    if kind == "instances" and id:
        return public(
            one(
                db,
                QUERY
                + " and i.id=? and (a.actor=? or (c.state is not null and ?)) order by a.actor=? desc limit 1",
                id,
                actor,
                int(role in ("admin", "judge")),
                actor,
            )
        )
    require(path in ("instances", "sources", "cases"), "未知路径", 404)
    items = available(db, actor, role, path == "cases")
    items = [
        r
        for r in items
        if matches(r, q.get("status"))
        and all(
            q.get(k, "") in ("", "all", r[k])
            for k in ("batch", "species", "scene", "source", "split", "permission")
        )
        and all(
            q.get(k, "") in ("", "all", str(int(r[k])), str(bool(r[k])).lower())
            for k in ("edge", "multi", "safe")
        )
    ]
    if path == "cases":
        items = [
            r
            for r in items
            if r["status"] in ("adjudicated", "disputed", "hold", "stale")
            or not r["safe"]
            and r["status"] == "pending"
        ]
    vis = q.get("visibility")
    vis = {"visible": "2", "partial": "1"}.get(vis, vis)
    if vis and vis != "all":
        items = [i for i in items if any(p and str(p["v"]) == vis for p in i["points"])]
    sort = q.get("sort", "id")
    require(sort in ("id", "species", "scene", "pending"), "不支持该排序")
    if sort == "pending":
        items.sort(key=lambda i: i["status"] != "pending")
    else:
        items.sort(key=lambda i: i[sort])
    start = int(q.get("offset", 0))
    limit = int(q.get("limit", 24))
    require(start >= 0 and 0 < limit <= 60, "分页范围无效")
    rows = items[start : start + limit]
    if path == "instances" and limit <= 24:
        page = (
            str(int(time.time()))
            + "."
            + store.sha(store.dump([r["assignment_id"] for r in rows]).encode())
        )
        for row in rows:
            row["page_token"] = (
                page + "." + page_signature(actor, page, row["assignment_id"])
            )
    return dict(items=rows, total=len(items), offset=start, limit=limit)


def write(db, who, path, b, key):
    actor, role, _ = who
    parts = path.split("/")
    kind = parts[0]
    if kind in ("bulk", "assignments", "instances"):
        require(role in ("admin", "reviewer"), "没有审核权限", 403)
    elif kind == "cases":
        require(role in ("judge", "admin"), "仅裁决人", 403)
    else:
        require(role == "admin", "仅管理员", 403)
    if path == "bulk":
        entries = b.get("items")
        require(isinstance(entries, list) and 1 <= len(entries) <= 24, "批量范围无效")
        pages, seen = set(), set()
        for row in entries:
            require(
                isinstance(row, dict) and row.get("visible") is True,
                "仅允许当前页可见项",
            )
            aid = row.get("assignment_id")
            page, _, sig = str(row.get("page_token")).rpartition(".")
            require(
                isinstance(aid, str)
                and aid not in seen
                and re.fullmatch(r"[0-9]{10}\.[a-f0-9]{64}", page)
                and 0 <= time.time() - int(page[:10]) <= 1800
                and hmac.compare_digest(
                    sig.encode(), page_signature(actor, page, aid).encode()
                ),
                "页面失效，请刷新",
                409,
            )
            pages.add(page)
            seen.add(aid)
        require(len(pages) == 1, "不能跨页批审", 409)
        return tasks.bulk(db, actor, b, key)
    if path == "batches":
        return tasks.batch(db, actor, b)
    if path == "jobs":
        return tasks.enqueue(db, actor, b)
    if path == "datasets/preflight":
        return datasets.preflight(db, actor, b)[0]
    if path == "datasets/freeze":
        return datasets.freeze(db, actor, b)
    if path == "exports":
        return datasets.export(db, actor, b)
    require(len(parts) == 3, "未知操作", 404)
    _, id, action = parts
    if (kind, action) == ("assignments", "revisions"):
        return revise(db, actor, id, b, key)
    if (kind, action) == ("instances", "masks"):
        return mask_edit(
            db, actor, one(db, QUERY + " and a.actor=? and i.id=?", actor, id), b
        )
    if (kind, action) == ("bulk", "undo"):
        return tasks.bulk(db, actor, b, key, id)
    if (kind, action) == ("batches", "assign"):
        return tasks.assign(db, actor, id, b)
    if (kind, action) == ("jobs", "control"):
        return tasks.control(db, actor, id, b.get("action"))
    if (kind, action) == ("cases", "resolve"):
        r = one(
            db,
            QUERY + " and c.state='disputed' and a.id=? and i.id=?",
            b.get("assignment_id"),
            id,
        )
        require(
            not db.execute(
                "select 1 from fp_assignment where batch=? and instance=? and actor=?",
                (r["batch"], id, actor),
            ).fetchone(),
            "裁决人不得兼任标注人",
            403,
        )
        require(
            r["revision"] == b.get("revision") and not public(r)["stale"],
            "提交已变化",
            409,
        )
        require(type(b.get("reason")) == str and b["reason"].strip(), "请填写裁决理由")
        db.execute(
            "update fp_case set state='adjudicated',chosen=?,revision=?,judge=?,reason=? where instance=? and batch=?",
            (r["assignment_id"], r["revision"], actor, b["reason"], id, r["batch"]),
        )
        return dict(id=id, status="adjudicated")
    raise HTTPException(404, "未知操作")


def transact(who, path, body, key):
    actor = who[0]
    digest = store.sha(store.dump([path, body]).encode())
    with store.database(True) as db:
        prior = db.execute(
            "select * from fp_event where actor=? and request=?", (actor, key)
        ).fetchone()
        if prior:
            require(digest == prior["digest"], "请求标识已使用", 409)
            saved = json.loads(prior["reply"])
            if "assignment_id" in saved:
                lookup(db, actor, saved["assignment_id"])
            return saved
        result = write(db, who, path, body, key)
        db.execute(
            "insert into fp_event(actor,request,action,digest,reply) values(?,?,?,?,?)",
            (actor, key, path, digest, store.dump(result)),
        )
        return result


@router.get(API + "/{path:path}")
def api_read(path: str, request: Request):
    who = identity(request)
    try:
        with store.database() as db:
            result = read(db, who, path, request.query_params)
        return (
            result
            if isinstance(result, Response)
            else JSONResponse(result, headers=PRIVATE)
        )
    except (ValueError, TypeError):
        raise HTTPException(422, "参数或专库配置无效")
    except (sqlite3.Error, OSError):
        raise HTTPException(503, "姿态专库或文件尚未就绪")


@router.post(API + "/{path:path}")
async def api_write(path: str, request: Request, background: BackgroundTasks):
    who = identity(request)
    require(not store.readonly() and who[1] != "observer", "只读模式", 403)
    require(
        request.headers.get("origin") == str(request.base_url).rstrip("/")
        and request.headers.get("sec-fetch-site", "same-origin") == "same-origin"
        and hmac.compare_digest(
            request.headers.get("x-csrf-token", "").encode(), who[2].encode()
        ),
        "来源或防伪令牌无效",
        403,
    )
    key = request.headers.get("idempotency-key", "")
    require(re.fullmatch("[A-Za-z0-9_-]{8,96}", key), "缺少请求编号")
    require(
        request.headers.get("content-type", "").split(";")[0] == "application/json",
        "仅允许JSON",
    )
    raw = bytearray()
    async for chunk in request.stream():
        require(len(raw) + len(chunk) <= 262144, "请求过大", 413)
        raw.extend(chunk)
    try:
        body = json.loads(raw)
        require(type(body) == dict, "请求体无效")
        result = await run_in_threadpool(transact, who, path, body, key)
    except sqlite3.IntegrityError:
        raise HTTPException(409, "版本或任务冲突")
    except (
        TypeError,
        ValueError,
        KeyError,
        OverflowError,
        RecursionError,
        sqlite3.ProgrammingError,
    ):
        raise HTTPException(422, "无效请求")
    except (OSError, sqlite3.Error):
        raise HTTPException(503, "专库不可用")
    if path.startswith("jobs") and result.get("status") == "running":
        background.add_task(tasks.run, who[0], result["id"])
    return JSONResponse(result, headers=PRIVATE)
