"""Only a disposable PG15 and in-process isolated storage for mutation tests."""
import csv
import io
import os
import secrets
import uuid

import pytest
from starlette.testclient import TestClient

from scripts.gcp_r31.gateway import Gateway, ROUTES, route
from scripts.gcp_r3.business import exercise


class Reply(io.BytesIO):
    def __init__(self, status, content, headers):
        super().__init__(content)
        self.status, self.length, self.getheader = status, len(content), headers.get


class Backend:
    def __init__(self, client=None):
        self.client = client
        self.status = 200

    def send(self, method, target, headers, body):
        self.sent = headers
        if self.client:
            resp = self.client.request(method, target, headers=headers, content=body)
            return io.BytesIO(), Reply(resp.status_code, resp.content, resp.headers)
        return io.BytesIO(), Reply(self.status, b"{}", {"Content-Type": "application/json", "Retry-After": "10"})


def client(backend):
    return TestClient(Gateway(backend), base_url="https://local", client=("127.0.0.1", 443))


def test_policy():
    from app.mobile import app
    with ROUTES.open() as infile:
        routes = {(r["方法"], r["路径"]): r["R31_policy"] for r in csv.DictReader(infile)}
    assert len(routes) == 31
    assert routes.keys() == {(m.upper(), p) for p, item in app.openapi()["paths"].items() for m in item}
    for (verb, path), policy in routes.items():
        literal = path.format(image_id=42, asset_key="v23.webp", asset_type="cover_list", species_id="fish",
                              client_record_id="local-1", upload_id=uuid.uuid4(), catch_id=uuid.uuid4())
        assert route(verb, literal, "") == policy
    assert route("GET", "/api/v1/catches", "limit=100&offset=200") == "USER_BEARER"
    assert route("GET", "/api/v1/catches", "limit=101") == "DENY"
    assert route("POST", "/api/v1/catches/" + str(uuid.uuid4()) + "/bside", "") == "DISABLED"


def test_boundary():
    mock = Backend()
    with client(mock) as c:
        for p in ("/", "/docs", "/openapi.json", "/api/v1/admin/fish", "/api/v1/catches/other"):
            assert c.get(p).status_code == 404
        assert c.get("/api/v1/me").status_code == 401
        assert c.get("/health", headers={"X-Serverless-Authorization": "invalid"}).status_code == 400
        headers = {"Authorization": "Bearer test", "Cookie": "a=b", "Forwarded": "host=invalid"}
        assert c.get("/api/v1/me", headers=headers).status_code == 200
        assert mock.sent["Authorization"] == headers["Authorization"]
        assert not {"Cookie", "Host", "Forwarded"} & mock.sent.keys()
        assert c.get("/health").json() == {"ready": True}
        assert "Authorization" not in mock.sent
        for code in (302, 408, 413, 429, 503):
            mock.status = code
            r = c.get("/api/v1/me", headers=headers)
            assert r.status_code == (502 if code == 302 else code)
            if code in (429, 503):
                assert r.headers["retry-after"] == "10"
        mock.status = 200
        assert c.post("/api/v1/auth/login", content=b"a"*65537).status_code == 413
        nonce = {"X-Yujian-Request": str(uuid.uuid4())}
        assert c.post("/api/v1/auth/login", json={}, headers=nonce).status_code == 200
        assert c.post("/api/v1/auth/login", json={}, headers=nonce).status_code == 409
        for _ in range(11):
            r = c.post("/api/v1/auth/login", json={"username": "test"})
        assert r.status_code == 429


@pytest.mark.skipif(os.getenv("R3_ISOLATED_TEST") != "1", reason="isolated PG15 required")
def test_pg_gateway(monkeypatch):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path("tests").resolve()))
    from test_user_catch_mvp import FakeBucket
    from app import mobile
    from app.db import SessionLocal, engine, init_db
    from app.models import AppUser, FishCatch
    from app.auth_api import create_access_token
    assert engine.url.host == "127.0.0.1" and engine.dialect.name == "postgresql"
    init_db()
    bucket = FakeBucket()
    monkeypatch.setenv("GCS_BUCKET", "test")
    monkeypatch.setenv("R3_MOBILE", "1")
    monkeypatch.setenv("USER_JWT_SECRET", secrets.token_hex(32))
    monkeypatch.setattr("google.cloud.storage.Client", lambda: type("Storage", (), {"bucket": lambda self, name: bucket})())
    with TestClient(mobile.app, base_url="https://testserver") as api, client(Backend(api)) as c:
        exercise(c)
        with SessionLocal() as db:
            user = db.query(AppUser).filter(AppUser.nickname == "重登验收").first()
            headers = {"Authorization": "Bearer " + create_access_token(user)}
            for start, total in ((1, 101), (101, 205)):
                for _ in range(start, total):
                    ident = str(uuid.uuid4())
                    db.add(FishCatch(id=ident, user_id=user.id, species_name="测试", species_id="test",
                                     image_url="/test", image_object_name="test", confidence=0, model_version="test"))
                db.commit()
                ids = []
                for offset in range(0, total, 100):
                    page = c.get(f"/api/v1/catches?limit=100&offset={offset}", headers=headers)
                    assert page.status_code == 200
                    ids.extend(x["id"] for x in page.json())
                assert len(set(ids)) == len(ids) == total


def test_binary_caps_and_restricted_endpoints():
    from PIL import Image
    stream = io.BytesIO()
    Image.new("RGB", (5, 6), "#224488").save(stream, format="PNG")
    image = stream.getvalue()
    backend = Backend()
    headers = {"Authorization": "Bearer one"}
    with client(backend) as c:
        for path in ("/api/v1/inference/upload", "/api/feedback/ingest"):
            assert c.post(path).status_code in (403, 404)
        assert c.get("/api/v1/catches/"+str(uuid.uuid4())+"/bside-status").status_code == 401
        assert c.post("/api/v1/catches/"+str(uuid.uuid4())+"/bside", headers=headers).status_code == 403
        path = "/api/v1/me/avatar"
        assert c.post(path, headers=headers, files={"image": image}).status_code == 400
        assert c.post(path, headers=headers, files={"file": image+b"a"*(5 << 20)}).status_code == 413
        assert c.post(path, headers=headers, files={"file": ("ok.png", image, "image/png")}).status_code == 200
        assert backend.sent["Content-Type"].startswith("multipart/form-data; boundary=")
        for path in ("/api/v1/fish/species/%252e%252e", "/api/v1/fish/species/a%2fb",
                     "/api/v1/catches?offset=1&offset=2", "/health?user=1"):
            assert c.get(path).status_code == 404
        assert c.get("/api/v1/me", headers=[("Authorization", "Bearer x"), ("Authorization", "Bearer y")]).status_code == 400


def test_unknown_length_and_connection_timeout():
    class Chunked(Backend):
        def send(self, method, target, headers, body):
            if self.status == 504:
                raise TimeoutError()
            response = Reply(200, b"\x00\xffdata", {"Content-Type": "image/webp"})
            response.length = None
            return io.BytesIO(), response
    backend = Chunked()
    with client(backend) as c:
        reply = c.get("/api/v1/fish/gallery/21/media")
        assert reply.content == b"\x00\xffdata"
        assert reply.headers["Cache-Control"] == "private, no-store"
        backend.status = 504
        assert c.get("/api/v1/fish/gallery/21/media").status_code == 504
