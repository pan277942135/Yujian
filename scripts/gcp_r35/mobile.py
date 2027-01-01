"""Replay R33 PG snapshots in a disposable mobile ORM with in-memory storage."""

import base64
import hashlib
import json
import sys
from types import SimpleNamespace
from unittest.mock import patch
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
import app.entry  # register related ORM tables
from app.db import Base
from app.fish_knowledge import api
from app.fish_knowledge.import_batch import FishKnowledgeAssetVersion
from app.models import SpeciesCatalog

signatures = []
for line in open(sys.argv[1]):
    values, encoded = json.loads(line)
    content = base64.b64decode(encoded)
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(
            SpeciesCatalog(species_key="demo", catalog_order=1, common_name_zh="测试")
        )
        db.add(
            api.FishSpecies(id="demo", name_cn="测试", category="测试", status="ACTIVE")
        )
        db.add(FishKnowledgeAssetVersion(**values))
        db.commit()
        listing = api.list_fish_species(db)[0]
        detail = api.get_fish_species_full_detail("demo", db)
        for item in (listing, detail):
            assert item.cover_hero_version_id == values["id"]
            assert item.cover_hero_image == values["image_url"]

        def blob(key):
            assert key == values["object_name"]
            return SimpleNamespace(
                exists=lambda client: True, download_as_bytes=lambda **kw: content
            )

        client = SimpleNamespace(bucket=lambda name: SimpleNamespace(blob=blob))
        with (
            patch.object(api.storage, "Client", return_value=client),
            patch.object(api, "get_bucket_name", return_value="lab"),
        ):
            response = api.get_knowledge_media(
                "demo", "cover_hero", values["image_url"].split("/")[-1], db
            )
            assert response.headers["cache-control"] == "no-store"
            assert (
                hashlib.sha256(response.body).hexdigest()
                == json.loads(values["metadata_json"])["derived_sha256"]
            )
            signatures.append(json.loads(values["metadata_json"])["derived_sha256"])
assert (
    len(signatures) == 3
    and signatures[0] != signatures[1]
    and signatures[0] == signatures[2]
)
print(
    "PG writer -> mobile list, full detail, media bytes passed for two publishes and restore"
)
