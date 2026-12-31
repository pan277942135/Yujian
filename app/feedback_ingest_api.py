from __future__ import annotations

import hashlib
import io
from PIL import Image
import mimetypes
import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from google.cloud import storage
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.factory import get_bucket_name
from app.flywheel import VALID_FEEDBACK_TYPES, feedback_dict, record_feedback
from app.historical_duplicate_closure import assert_training_authority_writable
from app.models import FeedbackEvent

router = APIRouter(tags=["feedback-ingest"])

MAX_FEEDBACK_IMAGE_BYTES = 15 * 1024 * 1024
_ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
_CONTENT_TYPE_SUFFIX = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


def _safe_event_component(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", value.strip())[:96]
    return cleaned or "event"


@router.post("/api/feedback/ingest")
async def ingest_app_feedback(
    source_event_id: str = Form(...),
    feedback_type: str = Form(...),
    source: str = Form(default="app"),
    model_version: str | None = Form(default=None),
    predicted_species: str | None = Form(default=None),
    confidence: float | None = Form(default=None),
    corrected_species: str | None = Form(default=None),
    user_note: str | None = Form(default=None),
    smoke: bool = Form(default=False),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Ingest one App feedback event plus its user-provided catch image.

    Normal requests persist the image in GCS and create an idempotent FeedbackEvent.
    ``smoke=true`` is reserved for authenticated UAT deployment checks: it performs
    the same multipart/image validation, writes a temporary GCS object, verifies DB
    connectivity, then deletes the object without creating a feedback event.
    """
    if not smoke:
        assert_training_authority_writable()
    event_id = source_event_id.strip()
    if not event_id:
        raise HTTPException(status_code=400, detail="source_event_id is required")
    feedback_kind = feedback_type.strip()
    if feedback_kind not in VALID_FEEDBACK_TYPES:
        raise HTTPException(status_code=400, detail=f"invalid feedback_type: {feedback_kind}")

    if not smoke:
        existing = db.scalar(select(FeedbackEvent).where(FeedbackEvent.source_event_id == event_id))
        if existing:
            return feedback_dict(existing)

    content_type = (file.content_type or "").lower().strip()
    if content_type not in _ALLOWED_CONTENT_TYPES:
        guessed = mimetypes.guess_type(file.filename or "")[0]
        if guessed in _ALLOWED_CONTENT_TYPES:
            content_type = guessed or ""
    if content_type not in _ALLOWED_CONTENT_TYPES:
        raise HTTPException(status_code=400, detail="feedback image must be JPEG, PNG, or WEBP")

    data = await file.read(MAX_FEEDBACK_IMAGE_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="feedback image is empty")
    if len(data) > MAX_FEEDBACK_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="feedback image exceeds 15 MB")

    try:
        with Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > 40000000:
                raise ValueError("dimensions")
            image.verify()
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(400, "invalid feedback image") from exc

    digest = hashlib.sha256(data).hexdigest()
    day = datetime.now(timezone.utc).strftime("%Y%m%d")
    suffix = _CONTENT_TYPE_SUFFIX[content_type]
    prefix = "feedback/smoke" if smoke else "feedback/app"
    object_name = f"{prefix}/{day}/{_safe_event_component(event_id)}_{digest[:16]}{suffix}"
    bucket_name = get_bucket_name()
    client = storage.Client()
    blob = client.bucket(bucket_name).blob(object_name)

    if smoke:
        try:
            if blob.exists(client):
                blob.delete(client)
            blob.upload_from_string(data, content_type=content_type, if_generation_match=0)
            blob.reload(client)
            if int(blob.size or 0) != len(data):
                raise RuntimeError("GCS smoke object size mismatch")
            db.scalar(select(1))
            blob.delete(client)
            return {
                "status": "ok",
                "smoke": True,
                "image_sha256": digest,
                "gcs_write_delete": True,
                "db_reachable": True,
            }
        except Exception as exc:
            db.rollback()
            try:
                if blob.exists(client):
                    blob.delete(client)
            except Exception:
                pass
            raise HTTPException(status_code=500, detail=f"feedback ingest smoke failed: {exc}") from exc

    try:
        if not blob.exists(client):
            blob.upload_from_string(data, content_type=content_type, if_generation_match=0)
        image_gcs_uri = f"gs://{bucket_name}/{object_name}"
        return record_feedback(
            db,
            source_event_id=event_id,
            feedback_type=feedback_kind,
            source=source,
            image_gcs_uri=image_gcs_uri,
            model_version=model_version,
            predicted_species=predicted_species,
            confidence=confidence,
            corrected_species=corrected_species,
            user_note=user_note,
        )
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"feedback ingest failed: {exc}") from exc
