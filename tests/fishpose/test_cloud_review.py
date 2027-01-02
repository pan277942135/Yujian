import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from scripts.fishpose.cloud_link import ServiceIdentity


def test_web_link_requires_verified_caller():
    app = FastAPI()

    @app.get("/")
    def example():
        return {"ok": True}

    def verify(token):
        if token == "bad":
            raise ValueError()
        return {"sub": token}

    client = TestClient(ServiceIdentity(app, "designated", verify))
    for token in ("", "other", "bad"):
        assert client.get("/", headers={"authorization": "Bearer " + token}).status_code == 403
    assert client.get("/", headers={"authorization": "Bearer designated"}).status_code == 200


def test_owner_and_reviewer_must_both_match(tmp_path, monkeypatch):
    from fastapi import HTTPException
    from app.fishpose import identity_provider as auth
    from app.fishpose.storage import dump, sha

    monkeypatch.setenv("FISHPOSE_DB_URL", "sqlite:///" + str(tmp_path / "fishpose.sqlite3"))
    monkeypatch.setenv("REGISTRY_DB_URL", "sqlite:///:memory:")
    profile = tmp_path / "reviewer.json"
    profile.write_text(dump(auth.provision("one", "synthetic-example-credential")))
    profile.chmod(0o600)
    auth.init()
    binding = {"owner": sha(b"owner"), "reviewer": sha(b"one")}
    for key in ("reviewer", "owner"):
        with pytest.raises(HTTPException):
            auth.web_session(sha(b"owner"), {**binding, key: sha(b"other")})
    ticket = auth.web_session(sha(b"owner"), binding)
    assert auth.authenticate(ticket)[:2] == ("one", "reviewer")
    auth.logout(ticket)
    with pytest.raises(HTTPException):
        auth.authenticate(ticket)
