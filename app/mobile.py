"""Cloud Run mobile surface. No console lifecycle hooks or training workers."""

import os
import secrets
from collections import OrderedDict
from time import monotonic

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteError

from app import auth_api, catches_api
from app.db import engine
from app.feedback_ingest_api import ingest_app_feedback
from app.fish_knowledge.api import router as knowledge
from app.inference_upload_api import upload_inference_asset


def check_environment():
    if not os.getenv("K_SERVICE"):
        return
    values = [
        os.getenv(k, "").strip()
        for k in ("USER_JWT_SECRET", "FEEDBACK_INGEST_KEY", "DB_PASSWORD")
    ]
    if len(set(values)) != 3 or any(
        len(v) < 32 or len(set(v)) < 10 or "local-development" in v for v in values
    ):
        raise RuntimeError("R3 requires independent managed secrets")
    project = os.getenv("R3_PROJECT", "")
    if (
        not project
        or project == "gemini-api-project-503706"
        or os.getenv("GCS_BUCKET") != project + "-r3-media"
        or os.getenv("CLOUD_SQL_CONNECTION_NAME") != project + ":asia-east1:yujian-r3"
        or os.getenv("DB_NAME") != "yujian_r3"
        or os.getenv("DB_USER") != "r3_app"
        or os.getenv("R3_MOBILE") != "1"
    ):
        raise RuntimeError("Invalid R3 target")


check_environment()
app = FastAPI(
    title="YuJian Mobile",
    version="3.0",
    openapi_url=None,
    docs_url=None,
    redoc_url=None,
)
windows = OrderedDict()


@app.middleware("http")
async def boundary(request: Request, call_next):
    # Per-instance burst protection. Do not trust arbitrary forwarded headers.
    if (
        os.getenv("K_SERVICE")
        and request.url.scheme != "https"
        and request.headers.get("x-forwarded-proto") != "https"
    ):
        return JSONResponse({"detail": "HTTPS required"}, 400)
    if request.method not in ("GET", "HEAD"):
        if os.getenv("R3_FROZEN") == "1":
            return JSONResponse({"detail": "writes paused"}, 503)
        key = (
            request.client.host if request.client else "",
            request.url.path.startswith("/api/v1/auth/"),
        )
        now = int(monotonic() // 60)
        window, n = windows.pop(key, (now, 0))
        n = n + 1 if window == now else 1
        windows[key] = (now, n)
        if len(windows) > 4096:
            windows.popitem(last=False)
        if n > (40 if key[1] else 180):
            return JSONResponse(
                {"detail": "稍后重试"}, 429, headers={"Retry-After": "60"}
            )
    try:
        response = await call_next(request)
    except Exception:
        return JSONResponse({"detail": "服务暂不可用"}, 503)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse({"detail": "请求字段无效"}, 422)


@app.exception_handler(StarletteError)
async def safe_error(request, exc):
    sensitive = request.url.path in ("/api/feedback/ingest", "/api/v1/inference/upload")
    detail = (
        "服务暂不可用"
        if exc.status_code >= 500
        else "上传请求被拒绝"
        if sensitive
        else exc.detail
    )
    return JSONResponse({"detail": detail}, exc.status_code, headers=exc.headers)


@app.get("/health")
def health():
    with engine.connect() as connection:
        connection.execute(text("SELECT id FROM users LIMIT 0"))
    return {
        "git_commit": os.getenv("APP_GIT_COMMIT"),
        "revision": os.getenv("K_REVISION"),
    }


def require_ingest(
    value: str | None = Depends(
        APIKeyHeader(name="X-YuJian-Ingest-Key", auto_error=False)
    ),
):
    expected = os.getenv("FEEDBACK_INGEST_KEY")
    if (
        not expected
        or not value
        or not secrets.compare_digest(expected.encode(), value.encode())
    ):
        raise HTTPException(403)


class Receipt(BaseModel):
    status: str = "ok"
    duplicate: bool = False
    smoke: bool = False
    db_reachable: bool | None = None
    gcs_write_delete: bool | None = None


for router in (auth_api.router, auth_api.me_router, catches_api.router, knowledge):
    app.include_router(router)
app.get("/api/v1/users/me")(auth_api.get_profile)
app.post(
    "/api/feedback/ingest",
    dependencies=[Depends(require_ingest)],
    response_model=Receipt,
)(ingest_app_feedback)
app.post(
    "/api/v1/inference/upload",
    dependencies=[Depends(require_ingest)],
    response_model=Receipt,
)(upload_inference_asset)
