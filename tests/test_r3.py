import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from test_user_catch_mvp import FakeBucket

from app import mobile
from app.auth_api import create_access_token
from app.db import SessionLocal, engine, init_db
from app.models import AppUser
from scripts.gcp_r3.business import exercise


@pytest.fixture
def integration(monkeypatch):
    if os.getenv("R3_ISOLATED_TEST") != "1" or engine.dialect.name != "postgresql":
        pytest.skip("requires isolated PG15")
    init_db()
    init_db()
    bucket = FakeBucket()
    monkeypatch.setenv("GCS_BUCKET", "test")
    monkeypatch.setenv("R3_MOBILE", "1")
    monkeypatch.setenv("USER_JWT_SECRET", secrets.token_hex(32))
    monkeypatch.setattr(
        "google.cloud.storage.Client",
        lambda: type("Storage", (), {"bucket": lambda self, name: bucket})(),
    )
    with TestClient(mobile.app, base_url="https://testserver") as client:
        yield client, bucket


def test_business(integration, monkeypatch):
    client, bucket = integration
    exercise(client)
    with SessionLocal() as db:
        user = db.scalar(
            select(AppUser).where(
                AppUser.nickname == "重登验收", AppUser.disabled.is_(False)
            )
        )
        token = create_access_token(user)
        headers = {"Authorization": "Bearer " + token}
        expired = create_access_token(
            user, datetime.now(timezone.utc) - timedelta(days=31)
        )
        assert (
            client.get(
                "/api/v1/me", headers={"Authorization": "Bearer " + expired}
            ).status_code
            == 401
        )

        def patch(name):
            return client.patch(
                "/api/v1/me/profile",
                headers=headers,
                json={"nickname": name, "profile_version": user.profile_version},
            ).status_code

        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(patch, ["A", "B"])) == [200, 409]
        path = "/api/v1/me/avatar"
        original = client.get(path + "/media", headers=headers).content
        assert (
            client.post(
                path,
                headers=headers,
                files={"file": ("file.jpg", b"x" * 5242881, "image/jpeg")},
            ).status_code
            == 413
        )
        monkeypatch.setattr(bucket, "test_iam_permissions", lambda *a, **kw: [])
        assert not client.get("/api/v1/catches/capabilities", headers=headers).json()[
            "idempotency_keys"
        ]
        with monkeypatch.context() as failure:

            def fail(*args):
                raise OSError("secret storage error")

            failure.setattr(bucket, "blob", fail)
            result = client.post(
                path,
                headers=headers,
                files={"file": ("file.jpg", original, "image/jpeg")},
            )
            assert result.status_code == 503 and "secret" not in result.text
        assert client.get(path + "/media", headers=headers).content == original
        user.disabled = True
        db.commit()
        assert client.get("/api/v1/me", headers=headers).status_code == 401


def test_surface():
    with TestClient(mobile.app) as client:
        for path in ("/api/feedback/ingest", "/api/v1/inference/upload"):
            assert client.post(path).status_code == 403
        for path in (
            "/docs",
            "/openapi.json",
            "/training",
            "/health/detector",
            "/api/admin/fish/assets",
        ):
            assert client.get(path).status_code == 404
        assert (
            "password"
            not in client.post(
                "/api/v1/auth/login", json={"password": "sensitive"}
            ).text
        )


def test_freeze_and_cloud_startup(monkeypatch):
    monkeypatch.setenv("R3_FROZEN", "1")
    with TestClient(mobile.app) as client:
        assert client.post("/api/v1/auth/register", json={}).status_code == 503
        assert client.get("/api/v1/me").status_code == 401
    monkeypatch.setenv("K_SERVICE", "yujian-r3-test")
    monkeypatch.setenv("USER_JWT_SECRET", "yujian-local-development-only-jwt-secret")
    with pytest.raises(RuntimeError):
        mobile.check_environment()
