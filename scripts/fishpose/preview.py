"""Run from repository root with python -m scripts.fishpose.preview PRIVATE_DIRECTORY."""

import argparse
import os
from pathlib import Path
import secrets
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--port", type=int, default=8417)
    parser.add_argument("--readonly", action="store_true")
    parser.add_argument("--review-only", action="store_true")
    parser.add_argument("--solo", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    base = args.directory.absolute()
    base.mkdir(mode=0o700, exist_ok=True)
    if (
        base.resolve() != base
        or base.stat().st_uid != os.getuid()
        or base.stat().st_mode & 0o077
    ):
        parser.error("Use a dedicated private directory with mode 0700")
    for name in ("console.key", "legacy.sqlite3", "fishpose.sqlite3"):
        path = base / name
        if path.is_symlink() or (
            path.exists() and (not path.is_file() or path.stat().st_nlink != 1)
        ):
            parser.error("Invalid preview file")
    key = base / "console.key"
    if not key.exists():
        key.write_text(secrets.token_urlsafe(24))
    if len(key.read_text().strip()) < 24:
        parser.error("Invalid local login key")
    # No inherited cloud, model, deployment or registry configuration.
    os.environ.clear()
    os.environ.update(
        HOME=str(base),
        PATH=str(Path(sys.executable).parent) + ":/usr/bin:/bin",
        REGISTRY_DB_URL="sqlite:///" + str(base / "legacy.sqlite3"),
        FISHPOSE_DB_URL="sqlite:///" + str(base / "fishpose.sqlite3"),
        CONSOLE_ACCESS_KEY=key.read_text().strip(),
        CONSOLE_COOKIE_SECURE="0",
        FISHPOSE_ENABLED="1",
        FISHPOSE_ISOLATED="1",
        FISHPOSE_SOURCE_MODE="fixture",
        FISHPOSE_READONLY=str(int(args.readonly)),
        FISHPOSE_ROLE="reviewer" if args.review_only else "admin",
        FISHPOSE_SOLO=str(int(args.solo)),
        ORT_DISABLE_TELEMETRY="1",
    )

    def guard(event, values):
        if event == "socket.connect" and isinstance(values[1], tuple):
            raise PermissionError("Outbound connections disabled in preview")

    sys.addaudithook(guard)
    from app.fishpose.storage import migrate, database
    from app.fishpose.domain import seed

    if not args.readonly:
        migrate()
        with database(True) as db:
            seed(db)
    from app.entry import app
    from fastapi.responses import Response
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    import uvicorn

    @app.middleware("http")
    async def preview_guard(request, call_next):
        if (
            request.method not in ("GET", "HEAD")
            and request.url.path != "/login"
            and not request.url.path.startswith("/api/legacy/fishpose/")
        ):
            return Response(status_code=403)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'self'; frame-ancestors 'none'; form-action 'self'"
        )
        return response

    if args.review_only:
        app.router.on_startup.clear()
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    print("Local login key file:", key, flush=True)
    uvicorn.run(
        app, host="127.0.0.1", port=args.port, proxy_headers=False, access_log=False
    )


if __name__ == "__main__":
    main()
