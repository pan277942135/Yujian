"""Exact origin for a dedicated SOLO HTTPS host behind a same-machine TLS gateway."""

import re

from starlette.datastructures import Headers
from starlette.responses import Response


def validate_host(host):
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    if len(host) > 253 or not re.fullmatch(rf"(?:{label}\.)+[a-z]{{2,63}}", host):
        raise ValueError("Expected a dedicated lowercase DNS name without port")


class ReviewGateway:
    def __init__(self, app, host):
        validate_host(host)
        self.app, self.host = app, host

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self.app(scope, receive, send)
        if scope["type"] != "http":
            return await send({"type": "websocket.close", "code": 1008})
        headers = Headers(scope=scope)
        peer = scope.get("client")
        # Uvicorn proxy_headers stays off. Never infer a host from a client header.
        if (
            not peer or peer[0] != "127.0.0.1"
            or headers.getlist("host") != [self.host]
            or headers.getlist("x-forwarded-proto") != ["https"]
            or (scope["method"] not in ("GET", "HEAD")
                and headers.getlist("origin") != ["https://" + self.host])
        ):
            return await Response(status_code=403)(scope, receive, send)

        async def secure(message):
            if message["type"] == "http.response.start":
                from starlette.datastructures import MutableHeaders

                outgoing = MutableHeaders(scope=message)
                outgoing["Cache-Control"] = "private, no-store"
                # A form with no-referrer sends a null Origin, even on this host.
                outgoing["Referrer-Policy"] = (
                    "same-origin" if scope["path"] == "/login" else "no-referrer"
                )
                outgoing["X-Content-Type-Options"] = "nosniff"
                outgoing["X-Frame-Options"] = "DENY"
            await send(message)

        await self.app(dict(scope, scheme="https", server=(self.host, 443)), receive, secure)
