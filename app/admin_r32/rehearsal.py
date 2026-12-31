"""Isolated rehearsal only. Excluded from the reader build and shared schemas."""

import base64, hashlib, io, json, secrets, time, uuid
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import Response
from sqlalchemy import text
from PIL import Image, ImageOps

roles = "COVER_LIST COVER_HERO TRANSPARENT_MAIN TRANSPARENT_ALT HERO IDENTIFICATION ECO GEAR SKILL".split()
required = dict(
    upload="editor",
    submit="editor",
    review="reviewer",
    publish="publisher",
    restore="publisher",
    status="account_admin",
)


def check(ok, code=409):
    if not ok:
        raise HTTPException(code)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def decode(data):
    check(0 < len(data) <= 6_000_000, 413)
    try:
        with Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as im:
            check(
                im.width * im.height <= 12000000
                and min(im.size) >= 128
                and im.n_frames == 1,
                422,
            )
            im.load()
            clean = ImageOps.exif_transpose(im).convert("RGBA")
            clean.info.clear()
            out = io.BytesIO()
            clean.save(out, "WEBP", quality=90)
            return out.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422)


class Workflow:
    def __init__(self, engine, store, enabled=False):
        self.engine, self.store, self.enabled = engine, store, enabled

    def execute(self, session, action, target, body, csrf, key):
        actor, permissions, secret = session
        check(
            self.enabled
            and actor
            and required[action] in permissions
            and secret
            and secrets.compare_digest(secret, csrf),
            403,
        )
        check(
            body.get("confirm") is True
            and 0 < len(body["reason"].strip()) <= 150
            and len(key) == 36,
            422,
        )
        check(abs(time.time() - body["issued"]) < 120, 403)
        fingerprint = sha(
            json.dumps([actor, action, target, body], sort_keys=True).encode()
        )
        with self.engine.begin() as conn:

            def run(q, **p):
                return conn.execute(text(q), p)

            check(run("select current_database()='r32_rehearsal'").scalar(), 403)
            run("select pg_advisory_xact_lock(hashtextextended(:k,32))", k=key)
            prior = run(
                "select fingerprint,result from audit where request=:k", k=key
            ).first()
            if prior:
                check(prior.fingerprint == fingerprint)
                return json.loads(prior.result)
            before = body["expected"]
            if action == "status":
                check(
                    target == "dedicated-test" and type(body["disabled"]) == bool, 403
                )
                row = run(
                    """update accounts set disabled=:d,token_version=token_version+1
                where id=:t and token_version=:v and disabled<>:d returning token_version""",
                    t=target,
                    v=before,
                    d=body["disabled"],
                ).first()
                check(row)
                result = {"token_version": row[0]}
            else:
                if action == "upload":
                    target = str(uuid.uuid4())
                    check(
                        body["role"] in roles
                        and body["species"] == "carp"
                        and body["content"].strip()
                        and before == 0,
                        422,
                    )
                    source = base64.b64decode(body["image"], validate=True)
                    data = decode(source)
                    generation = self.store.create(target, data)
                    run(
                        """insert into assets(id,editor,slot,content,source,digest,generation,state,revision)
                    values(:id,:actor,:slot,:content,:src,:digest,:gen,'DRAFT',1)""",
                        id=target,
                        actor=actor,
                        slot=body["role"],
                        content=body["content"],
                        src=sha(source),
                        digest=sha(data),
                        gen=generation,
                    )
                    state = "DRAFT"
                else:
                    slot = run(
                        "select slot from assets where id=:id", id=target
                    ).scalar()
                    check(slot, 404)
                    run("select pg_advisory_xact_lock(hashtextextended(:s,33))", s=slot)
                    row = run(
                        "select * from assets where id=:t for update", t=target
                    ).one()
                    check(row.revision == before)
                    check(
                        sha(self.store.read(target, row.generation)) == row.digest
                        and row.content.strip()
                    )
                    if action == "submit":
                        check(actor == row.editor, 403)
                        check(row.state == "DRAFT")
                        state = "SUBMITTED"
                    elif action == "review":
                        check(actor != row.editor, 403)
                        check(row.state == "SUBMITTED")
                        check(
                            type(body["visual"]) == bool
                            and type(body["content_ok"]) == bool,
                            422,
                        )
                        state = (
                            "APPROVED"
                            if body["visual"] and body["content_ok"]
                            else "REJECTED"
                        )
                        run(
                            "update assets set reviewer=:a where id=:t",
                            a=actor,
                            t=target,
                        )
                    else:
                        check(
                            actor not in [row.editor, row.reviewer] and row.reviewer,
                            403,
                        )
                        check(
                            row.state
                            == ("APPROVED" if action == "publish" else "ARCHIVED")
                        )
                        active = run(
                            "select id from assets where slot=:s and state='ACTIVE' for update",
                            s=slot,
                        ).scalar()
                        check(active == body["active"])
                        run(
                            "update assets set state='ARCHIVED',revision=revision+1 where id=:a",
                            a=active,
                        )
                        run(
                            """insert into cards(slot,version,content) values(:s,:v,:c) on conflict(slot)
                        do update set version=excluded.version,content=excluded.content""",
                            s=slot,
                            v=target,
                            c=row.content,
                        )
                        state = "ACTIVE"
                    run(
                        "update assets set state=:s,revision=revision+1 where id=:t",
                        s=state,
                        t=target,
                    )
                result = dict(id=target, state=state, revision=before + 1)
            run(
                """insert into audit(request,fingerprint,actor,action,target,prior,result,reason)
            values(:k,:f,:actor,:action,:t,:v,:r,:why)""",
                k=key,
                f=fingerprint,
                actor=actor,
                action=action,
                t=target,
                v=before,
                r=json.dumps(result),
                why=body["reason"],
            )
            return result


def create_app(workflow, authenticate):
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    prefix = "/admin/write/v1"

    def route(action):
        async def handle(request: Request, id: str = ""):
            session = authenticate(request)
            check(session and workflow.enabled and required[action] in session[1], 403)
            data = bytearray()
            async for part in request.stream():
                check(len(data) + len(part) <= 8100000, 413)
                data.extend(part)
            try:
                return workflow.execute(
                    session,
                    action,
                    id,
                    json.loads(data),
                    request.headers.get("x-csrf", ""),
                    request.headers.get("idempotency-key", ""),
                )
            except (ValueError, TypeError, KeyError, AttributeError):
                raise HTTPException(422)

        return handle

    app.post(prefix + "/assets")(route("upload"))
    for action in ("submit", "review", "publish", "restore"):
        app.post(prefix + "/assets/{id}/" + action)(route(action))
    app.patch(prefix + "/users/{id}/status")(route("status"))

    @app.get(prefix + "/assets/{id}/preview")
    def preview(request: Request, id: str):
        session = authenticate(request)
        check(
            workflow.enabled
            and session
            and set(session[1]) & {"editor", "reviewer", "publisher"},
            403,
        )
        with workflow.engine.connect() as conn:
            row = conn.execute(
                text("select generation,digest from assets where id=:id"), dict(id=id)
            ).first()
            check(row, 404)
            data = workflow.store.read(id, row.generation)
            check(sha(data) == row.digest)
            return Response(
                data,
                media_type="image/webp",
                headers={"Cache-Control": "private, no-store"},
            )

    return app
