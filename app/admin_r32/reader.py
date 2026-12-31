import hashlib, io, json, os, re, time, threading
from datetime import date, datetime, timezone
from pathlib import Path
from functools import lru_cache
import jwt
from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.responses import Response, FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
from sqlalchemy import create_engine, text
from google.cloud.sql.connector import Connector, IPTypes
from google.cloud import storage
from google.api_core.exceptions import Forbidden, NotFound
from PIL import Image, ImageOps

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
base = Path(__file__).parent
env = os.environ
api = "/admin/api/v1"
slots = "COVER_HERO HERO IDENTIFICATION ECO GEAR SKILL".split()
versions = "fish_knowledge_asset_versions"
species_sql = """from fish_species s join species_catalog c on c.species_key=s.id where s.status='ACTIVE'"""
keys = jwt.PyJWKClient("https://www.googleapis.com/oauth2/v3/certs", timeout=5)
aud = "32555940559.apps.googleusercontent.com"


def identity(req):
    token = req.headers["x-r32-identity"]
    if len(token) > 4096:
        raise ValueError()
    d = jwt.decode(
        token,
        keys.get_signing_key_from_jwt(token).key,
        algorithms=["RS256"],
        audience=aud,
        issuer="https://accounts.google.com",
        options={"require": ["exp", "iat", "sub"]},
    )
    return (
        d["email_verified"] is True
        and d["email"] == env["OWNER"]
        and d["sub"] == env["OWNER_SUB"]
        and bool(d["sub"])
    )


rate = {}


@app.middleware("http")
async def gate(req: Request, next_call):
    minute = int(time.time() / 60)
    if minute not in rate:
        rate.clear()
    rate[minute] = rate.get(minute, 0) + 1
    try:
        if rate[minute] > 300:
            res = Response(status_code=429)
        elif req.headers.get("sec-fetch-site", "none") not in (
            "none",
            "same-origin",
        ) or not await run_in_threadpool(identity, req):
            res = Response(status_code=403)
        else:
            try:
                res = await next_call(req)
            except Exception as error:
                print("dependency", type(error).__name__)
                res = Response(status_code=503)
    except Exception:
        res = Response(status_code=403)
    res.headers.update(
        {
            "Cache-Control": "private, no-store",
            "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
        }
    )
    return res


@app.exception_handler(422)
async def invalid(req, exc):
    return Response(status_code=422)


@app.get("/admin/")
def home():
    return FileResponse(base / "index.html")


@app.get("/admin/{file}")
def static(file: str):
    if file not in ("ui.js", "style.css"):
        raise HTTPException(404)
    return FileResponse(base / file)


@app.post("/admin/logout")
def logout(req: Request):
    if req.headers.get("x-r32-action") != "logout":
        raise HTTPException(403)
    return Response(
        status_code=204, headers={"Clear-Site-Data": '"cache", "cookies", "storage"'}
    )


@app.get(api + "/me")
def me():
    return dict(
        account=env["OWNER"],
        media=env.get("MEDIA_SUB") == env["OWNER_SUB"],
        revision=env.get("K_REVISION", "local"),
    )


@lru_cache
def db():
    connector = Connector(refresh_strategy="LAZY")
    return create_engine(
        "postgresql+pg8000://",
        creator=lambda: connector.connect(
            env["INSTANCE"],
            "pg8000",
            ip_type=IPTypes.PRIVATE,
            user="r32_reader",
            password=env["DB_PASSWORD"],
            db="yujian_r3",
        ),
        pool_size=2,
        max_overflow=0,
        pool_timeout=4,
        pool_pre_ping=True,
        hide_parameters=True,
    )


def query(sql, **params):
    with db().begin() as con:
        con.exec_driver_sql("SET TRANSACTION READ ONLY")
        con.exec_driver_sql("SET LOCAL TIME ZONE 'UTC'")
        con.exec_driver_sql("SET LOCAL statement_timeout='4s'")
        return [dict(r) for r in con.execute(text(sql), params).mappings()]


def one(sql, **params):
    rows = query(sql, **params)
    if not rows:
        raise HTTPException(404)
    return rows[0]


@app.get(api + "/health")
def health():
    return one(
        "select current_user='r32_reader' and current_setting('transaction_read_only')='on' as ready"
    )


@app.get(api + "/overview")
def overview():
    return (
        one(f"""select now() sampled_at,(select count(*) from users) users,
    (select count(*) from fish_catches where deleted_at is null) catches,
    (select count(*) {species_sql}) species,
    (select count(distinct (species_id,asset_role)) from {versions} where status='ACTIVE' and asset_role in ('COVER_HERO','HERO','IDENTIFICATION','ECO','GEAR','SKILL') and species_id in (select s.id {species_sql})) active_slots,
    true ready""")
        | {
            "historical": len(history()) if history() else None,
            "origin": "历史、新增与合成记录未区分",
        }
    )


def page(sql, cursor, limit, **p):
    rows = query(sql + " limit :n offset :off", n=limit + 1, off=cursor, **p)
    return dict(items=rows[:limit], next=cursor + limit if len(rows) > limit else None)


limit_q = Query(20, ge=1, le=100)
cursor_q = Query(0, ge=0, le=100000)
users_sql = """select u.id,left(u.nickname,1)||'••' nickname,u.disabled,u.created_at,
u.avatar_object_name is not null avatar,(select count(*) from fish_catches f where f.user_id=u.id and f.deleted_at is null) catches"""


@app.get(api + "/users")
def users(
    q: str = Query("", max_length=64),
    status: str = Query("", pattern="^(enabled|disabled)?$"),
    cursor: int = cursor_q,
    limit: int = limit_q,
):
    return page(
        users_sql
        + " from users u where strpos(lower(u.nickname),lower(:q))>0"
        + (" and u.disabled=:disabled" if status else "")
        + " order by u.created_at desc,u.id",
        cursor,
        limit,
        q=q,
        disabled=status == "disabled",
    )


@app.get(api + "/users/{id}")
def user(id: str):
    return one(
        users_sql
        + ",p.ai_model_improvement_enabled consent from users u left join user_privacy_settings p on p.user_id=u.id where u.id=:id",
        id=id,
    )


catch_sql = """select id,user_id,species_id,species_name,length_cm,weight_kg,captured_at,bside_status,
image_object_name is not null as photo,bside_result_object_name is not null as bside from fish_catches where deleted_at is null"""


@app.get(api + "/catches")
def catches(
    user_id: str = "",
    species_id: str = "",
    start: date | None = Query(None, alias="from"),
    end: date | None = Query(None, alias="to"),
    cursor: int = cursor_q,
    limit: int = limit_q,
):
    sql = catch_sql
    if user_id:
        sql += " and user_id=:uid"
    if species_id:
        sql += " and species_id=:sid"
    if start:
        sql += (
            " and captured_at >= cast(:start as timestamp) at time zone 'Asia/Shanghai'"
        )
    if end:
        sql += " and captured_at < cast(cast(:end as date)+1 as timestamp) at time zone 'Asia/Shanghai'"
    return page(
        sql + " order by captured_at desc,id",
        cursor,
        limit,
        uid=user_id,
        sid=species_id,
        start=start,
        end=end,
    )


@app.get(api + "/catches/{id}")
def catch(id: str):
    return one(catch_sql + " and id=:id", id=id)


@app.get(api + "/species")
def species(cursor: int = cursor_q, limit: int = limit_q):
    return page(
        f"""select s.id,s.name_cn,(select count(distinct asset_role) from {versions} v
    where v.species_id=s.id and v.status='ACTIVE' and asset_role in ('COVER_HERO','HERO','IDENTIFICATION','ECO','GEAR','SKILL')) active_slots {species_sql} order by c.catalog_order,s.id""",
        cursor,
        limit,
    )


@app.get(api + "/species/{id}")
def detail(id: str):
    row = one("select s.id,s.name_cn " + species_sql + " and s.id=:id", id=id)
    rows = query(
        f"""select v.id,v.asset_role,v.version,v.status,r.visual_qa_result,r.content_qa_result
    from {versions} v left join lateral (select visual_qa_result,content_qa_result from fish_knowledge_asset_reviews where version_id=v.id order by id desc limit 1) r on true
    where v.species_id=:id order by v.version desc,v.id desc limit 500""",
        id=id,
    )
    return row | dict(
        slots={
            s: next(
                (
                    r["id"]
                    for r in rows
                    if r["asset_role"] == s and r["status"] == "ACTIVE"
                ),
                None,
            )
            for s in slots
        },
        versions=rows,
    )


def history():
    return json.loads(env.get("HISTORY", "{}"))


def fingerprint(key):
    return hashlib.sha256(key.encode()).hexdigest()


prefixes = dict(
    avatar="user_avatars", catch="user_catches", bside="fish-bside", asset="fish-assets"
)


def valid(kind, key, owner):
    return bool(
        key
        and re.fullmatch(r"[a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)+", key)
        and not {".", ".."}.intersection(key.split("/"))
        and key.startswith(
            prefixes[kind] + "/" + (owner + "/" if kind != "asset" else "")
        )
    )


@lru_cache
def bucket():
    return storage.Client().bucket(env["BUCKET"])


@app.get(api + "/gaps")
def gaps(cursor: int = cursor_q, limit: int = limit_q):
    refs = history()
    rows = query(
        f"""select object_name,bool_or(status='ACTIVE') active,count(*) refs from {versions} group by object_name order by object_name limit 5000"""
    )
    objects = {fingerprint(r["object_name"]): r for r in rows}
    ids = sorted(set(refs) | set(objects))

    def check(h):
        r = objects.get(h, {})
        key = r.get("object_name")
        state = "待核"
        if key and valid("asset", key, ""):
            try:
                if bucket().blob(key).exists(timeout=2, retry=None):
                    state = "已恢复" if h in refs else "存在"
                else:
                    state = (
                        "当前生效缺失"
                        if r["active"]
                        else (
                            "历史缺失"
                            if h in refs
                            else "新增异常" if refs else "缺失待核"
                        )
                    )
            except Forbidden:
                state = "无权限"
            except Exception:
                pass
        return dict(
            reference=h[:12],
            historical=h in refs if refs else None,
            active=r.get("active"),
            refs=r.get("refs", refs.get(h)),
            state=state,
        )

    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(4) as pool:
        items = list(pool.map(check, ids[cursor : cursor + limit]))
    return dict(items=items, next=cursor + limit if len(ids) > cursor + limit else None)


media_sql = dict(
    avatar="select avatar_object_name obj,id owner from users where id=:id",
    catch="select image_object_name obj,user_id owner from fish_catches where deleted_at is null and id=:id",
    bside="select bside_result_object_name obj,user_id owner from fish_catches where deleted_at is null and id=:id",
    asset=f"select object_name obj,species_id owner from {versions} where id=:id",
)
decode_lock = threading.Lock()


@app.get(api + "/media/{kind}/{id}")
def media(kind: str, id: str):
    if env.get("MEDIA_SUB") != env["OWNER_SUB"]:
        raise HTTPException(403)
    if kind not in media_sql or (
        kind == "asset" and not re.fullmatch("[0-9]{1,9}", id)
    ):
        raise HTTPException(404)
    print(
        "media_request", fingerprint(env["OWNER_SUB"])[:12], kind, fingerprint(id)[:12]
    )
    r = one(media_sql[kind], id=int(id) if kind == "asset" else id)
    if not valid(kind, r["obj"], r["owner"]):
        raise HTTPException(404)
    blob = bucket().blob(r["obj"])
    try:
        blob.reload(timeout=4, retry=None)
        if blob.size > 12000000:
            raise HTTPException(413)
        with decode_lock:
            data = blob.download_as_bytes(
                if_generation_match=blob.generation,
                timeout=6,
                retry=None,
                raw_download=True,
            )
            with Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as im:
                if im.width * im.height > 16000000:
                    raise HTTPException(413)
                im.thumbnail((640, 640))
                out = io.BytesIO()
                ImageOps.exif_transpose(im).convert("RGB").save(out, "JPEG", quality=84)
                return Response(out.getvalue(), media_type="image/jpeg")
    except Forbidden:
        raise HTTPException(403)
    except NotFound:
        raise HTTPException(404)
