import secrets

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from test_fish_knowledge_assets_v13_upload import (
    MemoryBucket,
    MemoryStorageClient,
    _png,
)

from app import r3_admin as admin
from app.db import Base, get_db
from app.fish_knowledge.api import router
from app.models import SpeciesCatalog


def test_six_roles(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path}/r3.db")
    Base.metadata.create_all(engine)
    session = sessionmaker(engine, autoflush=False)

    def local_db():
        with session() as db:
            yield db

    public = FastAPI()
    public.include_router(router)
    public.dependency_overrides[get_db] = local_db
    monkeypatch.setitem(admin.app.dependency_overrides, get_db, local_db)
    storage = MemoryStorageClient(MemoryBucket())
    monkeypatch.setenv("GCS_BUCKET", "test-bucket")
    monkeypatch.setattr("google.cloud.storage.Client", lambda: storage)
    keys = {}
    for role in ("EDITOR", "REVIEWER", "PUBLISHER"):
        value = secrets.token_hex(32)
        keys[role] = {"X-R3-Key": value}
        monkeypatch.setenv(f"R3_{role}_KEY", value)
    species = admin.TEST_SPECIES
    with session() as db:
        db.add(
            SpeciesCatalog(
                species_key=species,
                catalog_order=1,
                common_name_zh="合成测试",
                status="active",
            )
        )
        db.flush()
        db.add(
            admin.FishSpecies(
                id=species, name_cn="合成测试", category="合成", status="ACTIVE"
            )
        )
        db.commit()
    api = TestClient(public)
    private = TestClient(admin.app)
    prefix = admin.prefix

    def detail():
        return api.get(f"/api/v1/fish/species/{species}/detail").json()

    def publish(role, i):
        data = _png(
            (i * 25, 58, 61),
            size=(1346, 1846) if role == "COVER_HERO" else (1254, 1254),
        )
        response = private.post(
            prefix + "/single-upload",
            data={"asset_role": role},
            files={"file": ("upload.png", data, "image/png")},
            headers=keys["EDITOR"],
        )
        assert response.status_code == 200, response.text[:300]
        uploaded = response.json()
        assert "version" in uploaded, str(uploaded)[:500]
        vid = uploaded["version"]["id"]
        path = prefix + f"/versions/{vid}"
        assert (
            private.post(path + "/activate", headers=keys["EDITOR"]).status_code == 403
        )
        assert (
            private.post(path + "/activate", headers=keys["PUBLISHER"]).status_code
            == 409
        )
        if role != "COVER_HERO":
            result = private.put(
                prefix + f"/roles/{role}/content",
                headers=keys["EDITOR"],
                json={
                    "version_id": vid,
                    "title": "测试",
                    "structured_content": {"type": role, "description": "合成"},
                },
            )
            assert result.status_code == 200, result.text[:300]
        for stage in ("visual", "content"):
            result = private.put(
                path + "/review",
                headers=keys["REVIEWER"],
                json={
                    "batch_id": uploaded["batch_id"],
                    stage + "_qa_result": "PASS",
                    stage + "_qa_note": "synthetic",
                },
            )
            assert result.status_code == 200, result.text[:300]
        active = private.post(path + "/activate", headers=keys["PUBLISHER"])
        assert active.status_code == 200, active.text[:300]
        assert api.get(active.json()["image_url"]).status_code == 200
        return vid

    cover = publish("COVER_HERO", 1)
    roles = ("HERO", "IDENTIFICATION", "ECO", "GEAR", "SKILL")
    expected = {role: publish(role, i + 2) for i, role in enumerate(roles)}
    first = detail()
    listing = api.get("/api/v1/fish/species").json()[0]
    assert listing["cover_hero_version_id"] == first["cover_hero_version_id"] == cover
    assert listing["cover_hero_status"] == first["cover_hero_status"] == "ACTIVE"
    assert listing["cover_hero_image"] == first["cover_hero_image"]
    replacement = publish("HERO", 7)
    assert {
        k: v["version_id"] for k, v in detail()["knowledge_assets"].items()
    } == dict(expected, HERO=replacement)
    for vid, action in ((replacement, "withdraw"), (expected["HERO"], "activate")):
        response = private.post(
            prefix + f"/versions/{vid}/{action}", headers=keys["PUBLISHER"]
        )
        assert response.status_code == 200, response.text[:300]
    assert detail()["knowledge_assets"] == first["knowledge_assets"]
