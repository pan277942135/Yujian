"""Private test-species publication operations. Not mounted on the mobile app."""

import json
import os
import secrets

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from sqlalchemy import select

from app.db import get_db
from app.fish_knowledge import import_batch as assets
from app.fish_knowledge.publication import (
    CARD_ROLES,
    FishKnowledgePublicationAudit,
    FishSpecies,
    _find_bound_card,
    publish_asset_version,
)

app = FastAPI(openapi_url=None)
TEST_SPECIES = "r3_synthetic"
prefix = "/api/v1/admin/fish/assets"


def require(role):
    def check(x_r3_key: str = Header("")):
        expected = os.getenv("R3_" + role + "_KEY", "")
        if len(expected) < 32 or not secrets.compare_digest(
            expected.encode(), x_r3_key.encode()
        ):
            raise HTTPException(403)
        if (
            len(
                {
                    os.getenv("R3_" + r + "_KEY")
                    for r in ("EDITOR", "REVIEWER", "PUBLISHER")
                }
            )
            != 3
        ):
            raise HTTPException(503)

    return Depends(check)


def locked(db, version_id):
    version = db.get(assets.FishKnowledgeAssetVersion, version_id, with_for_update=True)
    if not version or version.species_id != TEST_SPECIES:
        raise HTTPException(404)
    return version


@app.post(prefix + "/single-upload", dependencies=[require("EDITOR")])
async def upload(
    asset_role: str = Form(...), file: UploadFile = File(...), db=Depends(get_db)
):
    return await assets.upload_single_asset_v13(
        TEST_SPECIES, asset_role, file, False, False, db
    )


@app.put(prefix + "/versions/{version_id}/review", dependencies=[require("REVIEWER")])
def review(version_id: int, payload: assets.AssetReviewPayload, db=Depends(get_db)):
    locked(db, version_id)
    payload.visual_qa_reviewer = payload.content_qa_reviewer = payload.reviewer = (
        "r3-reviewer"
    )
    return assets.review_asset_version_v13(version_id, payload, db)


@app.post(
    prefix + "/versions/{version_id}/activate", dependencies=[require("PUBLISHER")]
)
def activate(version_id: int, db=Depends(get_db)):
    version = locked(db, version_id)
    if version.status == "ARCHIVED":
        version.status = "DRAFT"
        db.flush()
    return publish_asset_version(db, version_id, actor="r3-publisher")


@app.post(
    prefix + "/versions/{version_id}/withdraw", dependencies=[require("PUBLISHER")]
)
def withdraw(version_id: int, db=Depends(get_db)):
    version = locked(db, version_id)
    db.scalar(
        select(FishSpecies)
        .where(FishSpecies.id == version.species_id)
        .with_for_update()
    )
    role = assets._asset_role_for_version(version)
    if version.status != "ACTIVE" or role not in CARD_ROLES | {"COVER_HERO"}:
        raise HTTPException(409)
    if role in CARD_ROLES:
        card = _find_bound_card(db, version, role)
        if card is None:
            raise HTTPException(409)
        card.status = "DRAFT"
    version.status = "ARCHIVED"
    db.add(
        FishKnowledgePublicationAudit(
            species_id=version.species_id,
            asset_role=role,
            asset_version_id=version_id,
            publication_status="WITHDRAWN",
            actor="r3-publisher",
            validation_json=json.dumps({"role": role}),
        )
    )
    db.commit()
    return {"status": "WITHDRAWN"}


@app.put(prefix + "/roles/{role}/content", dependencies=[require("EDITOR")])
def content(role: str, payload: assets.BoundCardContentPayload, db=Depends(get_db)):
    locked(db, payload.version_id)
    payload.actor = "r3-editor"
    return assets.update_bound_card_content(TEST_SPECIES, role, payload, db)
