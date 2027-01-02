"""Private, single-process SOLO service. No production environment inherited."""

import argparse, os, secrets, sys, json, threading
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--port", type=int, default=8426)
    parser.add_argument("--readonly", action="store_true")
    parser.add_argument("--provision", metavar="SUBJECT")
    parser.add_argument("--https-host", help="Dedicated DNS name on a local TLS gateway")
    parser.add_argument("--probe", choices=("synthetic", "approved"))
    parser.add_argument("--cloud-ip")
    parser.add_argument("--link-dir", type=Path)
    parser.add_argument("--practice-dir", type=Path)
    args = parser.parse_args()
    binding = None
    if args.cloud_ip:
        import ipaddress
        ip = ipaddress.IPv4Address(args.cloud_ip)
        if not (ip.is_private and not ip.is_unspecified and not ip.is_loopback
                and args.https_host and args.link_dir and args.practice_dir):
            parser.error("Private Web integration requires a private address and TLS")
        binding = json.loads((args.link_dir / "bridge.json").read_text())
        if not binding["service_id"].isdecimal():
            parser.error("Missing service identity")
    if args.probe and args.provision:
        parser.error("Provision separately")
    if args.https_host is not None:
        from scripts.fishpose.review_gateway import validate_host

        validate_host(args.https_host)
        if args.provision:
            parser.error("Provision separately")
    os.umask(0o077)
    base = args.directory.absolute()
    base.mkdir(mode=0o700, exist_ok=True)
    if (
        base.resolve() != base
        or base.stat().st_uid != os.getuid()
        or base.stat().st_mode & 0o077
    ):
        parser.error("Dedicated private directory required")
    for path in base.iterdir():
        if (
            path.is_symlink()
            or path.stat().st_uid != os.getuid()
            or path.stat().st_mode & 0o077
            or path.stat().st_nlink != 1
        ):
            parser.error("Untrusted file")
    permitted = "FISHPOSE_AUDIT_READONLY_DSN FISHPOSE_ACCESS_FILE FISHPOSE_CATALOG_FILE FISHPOSE_AUDIT_BUCKET FISHPOSE_ALLOWED_BATCHES FISHPOSE_MAGIC_DIR FISHPOSE_MAGIC_MANIFEST_SHA256 GOOGLE_APPLICATION_CREDENTIALS CHROMIUM_BIN FISHPOSE_NODE PLAYWRIGHT_BROWSERS_PATH".split()
    cfg = {k: os.environ[k] for k in permitted if k in os.environ}
    os.environ.clear()
    os.environ.update(
        cfg,
        HOME=str(base),
        PATH=str(Path(sys.executable).parent) + ":/usr/bin:/bin",
        FISHPOSE_ISOLATED="1",
        FISHPOSE_ENABLED="1",
        FISHPOSE_READONLY=str(int(args.readonly)),
        FISHPOSE_SOURCE_MODE="approved_readonly",
        FISHPOSE_DB_URL="sqlite:///" + str(base / "fishpose.sqlite3"),
        REGISTRY_DB_URL="sqlite:///" + str(base / "legacy.sqlite3"),
        ORT_DISABLE_TELEMETRY="1",
        CONSOLE_ACCESS_KEY=secrets.token_urlsafe(40),
    )
    if args.probe:
        from scripts.fishpose.release_probe import run_probe

        run_probe(args.probe == "approved")
        return
    from app.fishpose import identity_provider as auth, storage, pilot

    if args.provision:
        password = secrets.token_urlsafe(32)
        account = auth.provision(args.provision, password)
        with (base / "reviewer.json").open("x") as f:
            json.dump(account, f)
        with (base / "private.key").open("x") as f:
            f.write(password)
        return
    auth.account()
    auth.init()
    if not args.readonly:
        storage.migrate()
    with storage.database(internal=True):
        pass
    from app.entry import app
    from app.secure import COOKIE_NAME, _configured_key, _cookie_value
    from app.db import init_db
    from fastapi import HTTPException
    from fastapi.responses import JSONResponse, RedirectResponse, Response, HTMLResponse
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    import uvicorn

    # Legacy startup starts the pool request worker and loads other models.
    # The dedicated process only needs the isolated schema.
    app.router.on_startup.clear()
    init_db(seed_assets=False)
    root = "/legacy/fishpose/review"

    @app.middleware("http")
    async def gate(request, call_next):
        path = request.url.path
        try:
            if path == "/health" and request.method == "GET":
                return JSONResponse(
                    {"service": "fishpose", "mode": "approved_readonly"}
                )
            if path == "/login":
                if request.method == "GET":
                    return HTMLResponse(
                        """<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>渔见 · 鱼体姿态快审</title><body style="margin:10vh auto;max-width:380px;padding:24px;font:17px system-ui;color:#113544"><h2>渔见 AI · 姿态快审</h2><p>仅限本人访问，登录后进入待审队列。</p><form method="post" action="/login"><input style="padding:12px" name="access_key" type="password" autocomplete="current-password" required placeholder="个人审核口令"><button style="padding:12px">进入快审</button></form></body></html>""",
                        headers={
                            "Cache-Control": "no-store",
                            "Content-Security-Policy": "frame-ancestors 'none'; form-action 'self'",
                        },
                    )
                if (
                    request.method != "POST"
                    or request.headers.get("origin")
                    != str(request.base_url).rstrip("/")
                    or int(request.headers.get("content-length", "9000")) > 8192
                ):
                    return Response(status_code=403)
                owner = request.headers.get("x-fp-owner")
                if owner and binding:
                    token = auth.web_session(owner, binding)
                else:
                    token = auth.login(str((await request.form()).get("access_key", "")))
                response = RedirectResponse(root, 303)
                for name, value in (
                    (auth.COOKIE, token),
                    (COOKIE_NAME, _cookie_value(_configured_key())),
                ):
                    response.set_cookie(
                        name, value, httponly=True, samesite="strict",
                        secure=args.https_host is not None, max_age=auth.TTL,
                    )
                return response
            if path == "/logout":
                auth.logout(request.cookies.get(auth.COOKIE, ""))
                response = RedirectResponse("/login", 303)
                for name in (auth.COOKIE, COOKIE_NAME):
                    response.delete_cookie(name)
                return response
            auth.authenticate(request.cookies.get(auth.COOKIE, ""))
            if binding:
                if path.startswith("/practice/"):
                    from scripts.fishpose.cloud_link import practice
                    return await practice(request, args.practice_dir)
                # Cloud Run holds only a scoped review ticket. Never send the
                # Legacy console credential through the public gateway.
                request.scope["headers"] = [
                    (k, v) for k,v in request.scope["headers"] if k != b"cookie"
                ] + [(b"cookie", (auth.COOKIE + "=" + request.cookies[auth.COOKIE]
                    + "; " + COOKIE_NAME + "=" + _cookie_value(_configured_key())).encode())]
            if path == "/":
                return RedirectResponse(root, 303)
            if not (
                path.startswith("/api/legacy/fishpose/")
                or (
                    request.method in ("GET", "HEAD")
                    and (
                        path == "/legacy"
                        or path.startswith(("/legacy/fishpose", "/static/"))
                    )
                )
            ):
                return Response(status_code=403)
            response = await call_next(request)
            response.headers["Cache-Control"] = "private, no-store"
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; frame-ancestors 'none'; form-action 'self'"
            )
            return response
        except HTTPException as e:
            if e.status_code == 401 and path.startswith("/legacy"):
                return RedirectResponse("/login", 303)
            return JSONResponse({"detail": e.detail}, status_code=e.status_code)

    if args.https_host:
        from scripts.fishpose.review_gateway import ReviewGateway

        app.add_middleware(ReviewGateway, host=args.https_host)
    else:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    if not args.readonly:
        threading.Thread(target=pilot.serve, daemon=True).start()
    tls = {}
    if binding:
        from scripts.fishpose.cloud_link import ServiceIdentity
        app = ServiceIdentity(app, binding["service_id"])
        tls = dict(ssl_keyfile=str(args.link_dir / "link.key"),
                   ssl_certfile=str(args.link_dir / "link.pem"))
    uvicorn.run(
        app, host=args.cloud_ip or "127.0.0.1", port=args.port, proxy_headers=False, access_log=False, **tls
    )


if __name__ == "__main__":
    main()
