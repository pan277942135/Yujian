"""Session-bound owner actions. Loaded only by the R33 Web revision."""

import os, json, hashlib, hmac, re, time, secrets
import requests
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2.id_token import fetch_id_token
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from webauthn import generate_authentication_options, options_to_json
from webauthn.helpers.structs import UserVerificationRequirement
from webauthn.helpers import bytes_to_base64url

PREFIX = "/admin/write/v1/"
ACTIONS = ("upload", "publish", "restore")
EXTRA = {
    "/admin/write/r35/" + k: "r35-" + k
    for k in ("upload", "config", "review", "publish", "restore", "account")
}
MAX = 10485760


def require(ok, status=403):
    if not ok:
        raise HTTPException(status)


def strict(pairs):
    require(len(dict(pairs)) == len(pairs), 400)
    return dict(pairs)


def parse(data):
    try:
        result = json.loads(data, object_pairs_hook=strict)
        require(isinstance(result, dict), 400)
        return result
    except ValueError:
        raise HTTPException(400)


def multipart(content, data):
    match = re.fullmatch(
        r"multipart/form-data; boundary=([A-Za-z0-9_-]{1,70})", content
    )
    require(match, 415)
    boundary = b"--" + match[1].encode()
    pieces = data.split(boundary)
    require(
        len(pieces) == 4 and pieces[0] == b"" and pieces[3] in (b"--", b"--\r\n"), 400
    )
    header = b'\r\nContent-Disposition: form-data; name="meta"\r\n\r\n'
    require(
        pieces[1].startswith(header)
        and pieces[1].endswith(b"\r\n")
        and len(pieces[1]) < 8192,
        400,
    )
    meta = parse(pieces[1][len(header) : -2])
    fmt = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}.get(
        meta.get("mime")
    )
    require(fmt, 415)
    head = (
        '\r\nContent-Disposition: form-data; name="image"; filename="upload.'
        + fmt
        + '"\r\nContent-Type: '
        + meta["mime"]
        + "\r\n\r\n"
    ).encode()
    require(pieces[2].startswith(head) and pieces[2].endswith(b"\r\n"), 400)
    return meta, pieces[2][len(head) : -2]


def invoke(action, entry, body, raw=b"", proof=None):
    url = os.environ["WRITER"]
    token = fetch_id_token(GoogleRequest(), url)
    meta = json.dumps(
        dict(
            action=action,
            key=entry["key"],
            epoch=entry["epoch"],
            time=int(time.time()),
            body=body,
            proof=proof,
        ),
        separators=(",", ":"),
    ).encode()
    payload = meta + b"\n" + raw
    signature = hmac.digest(os.environ["PROOF"].encode(), payload, "sha256").hex()
    r = requests.post(
        url + "/execute",
        headers={
            "Authorization": "Bearer " + token,
            "X-Identity": token,
            "X-Proof": signature,
        },
        data=payload,
        timeout=90,
        allow_redirects=False,
    )
    if r.status_code != 200:
        detail = "写服务暂不可用，请先重查版本"
        if r.status_code in (400, 403, 409, 413, 422) and r.headers.get(
            "content-type", ""
        ).startswith("application/json"):
            detail = r.json().get("detail", detail)
        raise HTTPException(r.status_code, detail)
    return r.json()


def install(app, active, session):
    def entry(req):
        e = active(req)
        e.setdefault("csrf", secrets.token_urlsafe(32))
        return e

    @app.get("/admin/api/v1/r35/journal")
    def journal(req: Request):
        return invoke("journal", entry(req), {})

    @app.get("/admin/api/v1/r35/{kind}")
    def library(req: Request, kind: str, key: str = "", n: int = 0, size: int = 192):
        require(
            kind in ("list", "media", "versions", "events", "reviews")
            and size in (192, 640, 1600),
            404,
        )
        if kind == "media":
            require(
                os.environ.get("MEDIA_SUB")
                and os.environ.get("MEDIA_SUB") == os.environ.get("OWNER_SUB")
            )
        e = entry(req)
        result = invoke("r35-" + kind, e, dict(key=key, n=n, size=size))
        if kind == "media":
            import base64
            from fastapi import Response

            return Response(base64.b64decode(result["image"]), media_type="image/webp")
        return dict(result, csrf=e["csrf"])

    @app.get("/admin/api/v1/asset-history/{sid}/{role}")
    def history(req: Request, sid: str, role: str):
        e = entry(req)
        return dict(
            invoke("history", e, dict(species_id=sid, role=role)), csrf=e["csrf"]
        )

    @app.get("/admin/api/v1/asset-history/{sid}/{role}/{key}")
    def preview(req: Request, sid: str, role: str, key: str):
        return invoke("preview", entry(req), dict(species_id=sid, role=role, id=key))

    @app.post("/auth/write-options")
    def options(req: Request):
        body = req.state.change
        action = body["action"]
        require(
            action
            in ("publish", "restore", "r35-publish", "r35-restore", "r35-account")
        )
        e = entry(req)
        nonce = secrets.token_bytes(32)
        challenge = hashlib.sha256(nonce + canonical(action, body["body"])).digest()
        e["step"] = (time.time() + 120, nonce, challenge)
        return JSONResponse(
            json.loads(
                options_to_json(
                    generate_authentication_options(
                        rp_id=req.headers["host"],
                        challenge=challenge,
                        user_verification=UserVerificationRequirement.REQUIRED,
                    )
                )
            )
        )

    async def change(req: Request):
        action = EXTRA.get(req.url.path, req.url.path[len(PREFIX) :])
        data = req.state.change
        body = data if action in ("upload", "r35-upload") else data["body"]
        require(body["request_id"] == req.headers.get("idempotency-key"))
        e = await run_in_threadpool(entry, req)
        proof = None
        if action in (
            "publish",
            "restore",
            "r35-publish",
            "r35-restore",
            "r35-account",
        ):
            step = e.pop("step", None)
            require(
                step
                and time.time() < step[0]
                and hashlib.sha256(step[1] + canonical(action, body)).digest()
                == step[2]
            )
            proof = dict(nonce=step[1].hex(), credential=data["credential"])
        return await run_in_threadpool(invoke, action, e, body, req.state.raw, proof)

    for path in EXTRA:
        app.add_api_route(path, change, methods=["POST"])
    for action in ACTIONS:
        app.add_api_route(PREFIX + action, change, methods=["POST"])


def canonical(action, body):
    return json.dumps([action, body], sort_keys=True, separators=(",", ":")).encode()


async def accept(req, active):
    path = req.url.path
    require(
        path in [PREFIX + a for a in ACTIONS] + list(EXTRA) + ["/auth/write-options"]
        and not req.url.query,
        404,
    )
    require(
        req.scope["raw_path"] == path.encode()
        and req.headers.get("sec-fetch-site") == "same-origin"
    )
    require(
        all(
            len(req.headers.getlist(k)) == 1
            for k in (
                "host",
                "origin",
                "content-length",
                "content-type",
                "x-csrf",
                "sec-fetch-site",
            )
        )
        and "transfer-encoding" not in req.headers
    )
    e = await run_in_threadpool(active, req)
    require(e.get("csrf") and secrets.compare_digest(e["csrf"], req.headers["x-csrf"]))
    upload = path in (PREFIX + "upload", "/admin/write/r35/upload")
    size = int(req.headers["content-length"])
    require(0 < size <= (MAX + 16384 if upload else 32768), 413)
    content = req.headers["content-type"]
    require(
        (
            content.startswith("multipart/form-data; boundary=")
            if upload
            else content == "application/json"
        ),
        415,
    )
    data = bytearray()
    async for chunk in req.stream():
        require(len(data) + len(chunk) <= size, 413)
        data.extend(chunk)
    require(len(data) == size, 400)
    req.state.change, req.state.raw = (
        multipart(content, bytes(data)) if upload else (parse(data), b"")
    )
