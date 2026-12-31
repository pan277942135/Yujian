"""Single-purpose ingress. No database, storage, user credentials or proxy configuration."""
import asyncio
import csv
import hashlib
import http.client
import ipaddress
import json
import os
import re
import secrets
import ssl
import threading
import time
from collections import OrderedDict
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from google.auth.compute_engine import IDTokenCredentials
from google.auth.transport.requests import Request as GoogleRequest
from PIL import Image
from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse

ROOT = Path(__file__).resolve().parents[2]
ROUTES = ROOT / "docs/backend/gcp-r31/routes.csv"
SEGMENT = r"[A-Za-z0-9_-]{1,128}"
UUID = r"[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}"
PARAMS = {
    "client_record_id": SEGMENT, "species_id": SEGMENT, "asset_type": SEGMENT,
    "asset_key": r"[a-zA-Z0-9_-]{1,128}\.(?:jpg|png|webp)",
    "image_id": r"[1-9][0-9]{0,17}", "catch_id": UUID, "upload_id": UUID,
}
UPLOAD = {
    "/api/v1/me/avatar": ("file", 5 << 20, 12_000_000),
    "/api/v1/catches/upload-image": ("image", 25 << 20, 40_000_000),
}
SAFE = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


def policies():
    with ROUTES.open(encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            parts = row["路径"].split("/")
            path = "/".join(PARAMS[p[1:-1]] if p.startswith("{") else re.escape(p) for p in parts)
            yield row["方法"], re.compile(path), row["R31_policy"]


RULES = tuple(policies())


def route(method, raw, query):
    if len(raw) > 512 or len(query) > 128:
        return "DENY"
    for verb, pattern, policy in RULES:
        if method != verb or not pattern.fullmatch(raw):
            continue
        if query:
            if (method, raw) != ("GET", "/api/v1/catches") or not re.fullmatch(
                r"(?:limit|offset)=[0-9]{1,8}(?:&(?:limit|offset)=[0-9]{1,8})?", query
            ):
                return "DENY"
            fields = parse_qsl(query)
            if len(dict(fields)) != len(fields) or not 1 <= int(dict(fields).get("limit", 1)) <= 100:
                return "DENY"
        return policy
    return "DENY"


def error(status, detail="请求不可用", **headers):
    return JSONResponse({"detail": detail}, status, headers={**SAFE, **headers})


class Limits:
    """Single event loop. No persistent IP, bearer, username or request bodies."""
    def __init__(self):
        self.windows = OrderedDict()

    def accept(self, group, value, limit):
        key = (group, hashlib.sha256(value.encode()).digest())
        now = int(time.monotonic() // 60)
        window, count = self.windows.pop(key, (now, 0))
        count = count + 1 if window == now else 1
        self.windows[key] = (now, count)
        if len(self.windows) > 16384:
            self.windows.popitem(last=False)
        return count <= limit


class Upstream:
    def __init__(self, url):
        u = urlsplit(url)
        if not re.fullmatch(r"https://yujian-r3-test-[a-z0-9-]+(?:\.[a-z0-9-]+)*\.run\.app", url):
            raise ValueError("private service URL required")
        self.host = u.hostname
        self.tls = ssl.create_default_context()
        self.lock = threading.Lock()
        self.request = GoogleRequest()
        self.identity = IDTokenCredentials(self.request, target_audience=url, use_metadata_identity_endpoint=True)

    def send(self, method, target, headers, body):
        with self.lock:
            if not self.identity.valid:
                self.identity.refresh(self.request)
            headers["X-Serverless-Authorization"] = "Bearer " + self.identity.token
        conn = http.client.HTTPSConnection(self.host, timeout=10, context=self.tls)
        try:
            conn.connect()
            conn.sock.settimeout(55)
            conn.request(method, target, body=body, headers=headers)
            return conn, conn.getresponse()
        except Exception:
            conn.close()
            raise


def inspect_image(file, limit):
    try:
        with Image.open(file) as image:
            return image.format in {"JPEG", "PNG", "WEBP"} and 0 < image.width * image.height <= limit
    except (OSError, ValueError, Image.DecompressionBombError):
        return False


def source(req):
    # Cloud Run appends the direct peer. Discard the entire user-supplied prefix.
    peer = req.client.host if req.client else ""
    if os.getenv("K_SERVICE"):
        peer = req.headers.getlist("x-forwarded-for")[-1].split(",")[-1].strip() if "x-forwarded-for" in req.headers else peer
    return str(ipaddress.ip_address(peer))


async def read_body(req, path):
    required = UPLOAD.get(path)
    maximum = required[1] + 65536 if required else 65536
    if len(req.headers.getlist("content-length")) != 1:
        return error(411)
    size = int(req.headers["content-length"])
    if not 0 < size <= maximum:
        return error(413)
    content = req.headers.get("content-type", "").split(";")[0].lower()
    if content != ("multipart/form-data" if required else "application/json"):
        return error(415)
    chunks = bytearray()
    async for chunk in req.stream():
        if len(chunks) + len(chunk) > size:
            return error(413)
        chunks.extend(chunk)
    if len(chunks) != size:
        return error(400)
    if required:
        name, cap, pixels = required
        try:
            # Parse a bounded copy for policy, forward the original boundary and bytes.
            async def receive():
                return {"type": "http.request", "body": bytes(chunks), "more_body": False}
            async with Request(req.scope, receive).form(max_files=1, max_fields=0) as form:
                if set(form) != {name} or not getattr(form[name], "size", 0):
                    return error(400)
                if form[name].size > cap:
                    return error(413)
                if not await asyncio.to_thread(inspect_image, form[name].file, pixels):
                    return error(400)
        except Exception:
            return error(400)
    return bytes(chunks)


class Gateway:
    def __init__(self, backend=None):
        self.backend = backend
        self.limit = Limits()

    async def forward(self, req, path, query, policy):
        if policy == "DENY":
            return error(404)
        if policy == "DISABLED":
            return error(403, "暂不支持生成")
        if ("x-serverless-authorization" in req.headers or "x-yujian-ingest-key" in req.headers
                or len(req.headers.getlist("authorization")) > 1):
            return error(400)
        headers = {"Accept-Encoding": "identity", "Connection": "close"}
        peer = source(req)
        auth = path.startswith("/api/v1/auth/")
        if not self.limit.accept("login" if auth else "peer", peer, 18 if auth else 360):
            return error(429, **{"Retry-After": "60"})
        bearer = req.headers.get("authorization", "")
        if policy == "USER_BEARER":
            if not re.fullmatch(r"Bearer [a-zA-Z0-9_.~-]{1,4096}", bearer):
                return error(401)
            if not self.limit.accept("user", bearer, 180):
                return error(429, **{"Retry-After": "60"})
            headers["Authorization"] = bearer
        body = None
        if req.method in ("PATCH", "POST", "PUT"):
            try:
                body = await asyncio.wait_for(read_body(req, path), 30)
            except TimeoutError:
                return error(408)
            if isinstance(body, Response):
                return body
            headers["Content-Type"] = req.headers["content-type"]
            if auth and path.endswith(("/register", "/login")):
                account = json.loads(body)
                if not isinstance(account, dict):
                    return error(400)
                if not self.limit.accept("account", str(account.get("username", "")).strip().casefold(), 10):
                    return error(429, **{"Retry-After": "60"})
        elif req.headers.get("content-length", "0") != "0" or "transfer-encoding" in req.headers:
            return error(400)
        if "x-yujian-request" in req.headers:
            nonce = req.headers["x-yujian-request"]
            if not re.fullmatch(UUID, nonce) or not self.limit.accept("request", bearer + nonce, 1):
                return error(409)
        if self.backend is None:
            self.backend = await asyncio.to_thread(Upstream, os.environ["R31_UPSTREAM"])
        target = path + ("?" + query if query else "")
        conn, response = await asyncio.to_thread(self.backend.send, req.method, target, headers, body)
        stream = False
        try:
            status = response.status
            if 300 <= status < 400:
                return error(502)
            if policy == "PUBLIC_MINIMAL":
                return JSONResponse({"ready": True}, headers=SAFE) if status == 200 else error(503)
            if status == 204:
                return Response(status_code=204, headers=SAFE)
            extra = {}
            retry = response.getheader("Retry-After", "")
            if status in (429, 503) and retry.isdigit():
                extra["Retry-After"] = str(min(int(retry), 3600))
            if status >= 500:
                return error(status, **extra)
            mime = response.getheader("Content-Type", "").split(";")[0].lower()
            if mime not in {"application/json", "image/jpeg", "image/png", "image/webp", "application/octet-stream"}:
                return error(502)
            if response.length is None:
                # Chunked replies have no size to validate up front. Bound before committing headers.
                data = await asyncio.to_thread(response.read, (32 << 20) + 1)
                if len(data) > 32 << 20:
                    return error(502)
                return Response(data, status, headers={**SAFE, **extra}, media_type=mime)
            if not 0 <= response.length <= 32 << 20:
                return error(502)

            async def chunks():
                try:
                    while part := await asyncio.to_thread(response.read, 65536):
                        yield part
                finally:
                    response.close()
                    conn.close()

            stream = True
            return StreamingResponse(chunks(), status, headers={**SAFE, **extra, "Content-Length": str(response.length)}, media_type=mime)
        finally:
            if not stream:
                response.close()
                conn.close()

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            await receive()
            await send({"type": "lifespan.startup.complete"})
            await receive()
            await send({"type": "lifespan.shutdown.complete"})
            return
        if scope["type"] != "http":
            return
        started = time.monotonic()
        status = 503
        try:
            req = Request(scope, receive)
            path = scope["raw_path"].decode("ascii")
            query = scope["query_string"].decode("ascii")
            if os.getenv("K_SERVICE") and req.headers.getlist("x-forwarded-proto") != ["https"]:
                reply = error(400)
            else:
                reply = await self.forward(req, path, query, route(req.method, path, query))
        except (ValueError, UnicodeError, KeyError):
            reply = error(400)
        except TimeoutError:
            reply = error(504)
        except Exception:
            reply = error(503)
        try:
            await reply(scope, receive, send)
            status = reply.status_code
        except Exception:
            status = 502
        finally:
            print(json.dumps({"event": "mobile", "status": status, "ms": round((time.monotonic() - started) * 1000),
                              "request": secrets.token_hex(10)}), flush=True)


app = Gateway()
