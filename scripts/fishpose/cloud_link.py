"""Private TLS transport restricted to the pinned Cloud Run Web identity."""
from pathlib import Path
import hashlib
import time

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.responses import Response
from google.oauth2 import id_token
from google.auth.transport.requests import Request

AUDIENCE = "https://fishpose.internal/review/v1"


class ServiceIdentity:
    def __init__(self, app, service_id, verify=None):
        self.app, self.service_id = app, service_id
        self.verify = verify or self.google
        self.verified = {}

    def google(self, token):
        digest = hashlib.sha256(token.encode()).digest()
        if self.verified.get(digest, 0) > time.time():
            return {"sub": self.service_id}
        claims = id_token.verify_oauth2_token(token, Request(), AUDIENCE)
        if claims["sub"] == self.service_id:
            self.verified = {digest: min(time.time()+300, claims["exp"])}
        return claims

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self.app(scope, receive, send)
        if scope["type"] != "http":
            return await send({"type": "websocket.close", "code": 1008})
        try:
            value, = Headers(scope=scope).getlist("authorization")
            kind, token = value.split()
            if kind != "Bearer":
                raise ValueError()
            claims = await run_in_threadpool(self.verify, token)
            valid = claims["sub"] == self.service_id
        except Exception:
            valid = False
        if not valid:
            return await Response(status_code=403)(scope, receive, send)
        # Only this verified service may act as the original local proxy.
        upstream = dict(scope, client=("127.0.0.1", 0),
                        headers=[h for h in scope["headers"] if h[0] != b"authorization"])
        return await self.app(upstream, receive, send)


async def practice(request, directory):
    """The synthetic process never receives an admin cookie or a real review token."""
    import httpx
    from app.secure import _cookie_value, COOKIE_NAME

    path = request.url.path.removeprefix("/practice")
    if not path.startswith(("/legacy/fishpose", "/api/legacy/fishpose/")):
        return Response(status_code=404)
    if request.method not in ("GET", "POST") or ".." in path or "\\" in path:
        return Response(status_code=403)
    headers = {k: request.headers[k] for k in ("content-type", "x-csrf-token", "idempotency-key")
               if k in request.headers}
    headers["origin"] = "http://127.0.0.1:8427"
    key = (Path(directory) / "console.key").read_text().strip()
    async with httpx.AsyncClient(trust_env=False, timeout=24) as client:
        r = await client.request(request.method, headers["origin"] + path,
            params=request.query_params.multi_items(), content=await request.body(),
            headers=headers, cookies={COOKIE_NAME: _cookie_value(key)})
    return Response(r.content, r.status_code, headers={"content-type": r.headers.get("content-type", "application/octet-stream")})
