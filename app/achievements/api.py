"""Authenticated, isolated AC extension. The default and R3 mobile routers stay unchanged."""

from datetime import date, timedelta
import re
from decimal import Decimal
import os
from pathlib import PurePosixPath
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import catches_api as legacy
from app.auth_api import get_current_user
from app.db import get_db
from app.models import AppUser, FishCatch, utcnow

from .engine import VERSION, SPECIES, exact
from .store import append, digest, execute, isolated, lock, one, replay
from .sync import sync

User = Annotated[AppUser, Depends(get_current_user)]
Db = Annotated[Session, Depends(get_db)]
Key = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")]
DAYS = 7
LOCAL = ZoneInfo("Asia/Shanghai")
routes = APIRouter(prefix="/api/v1/catches", tags=["user-catches"])


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Evidence(Strict):
    species_key: Key | None = None
    species_state: Literal["CONFIRMED", "PENDING"] | None = None
    local_day: date | None = None
    local_time: str | None = Field(None, pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9](:[0-5][0-9])?$")
    precision: Literal["UNKNOWN", "DAY", "MINUTE", "SECOND"] = "UNKNOWN"
    offset_min: int | None = Field(None, strict=True, ge=-720, le=840)
    time_confirmed: bool = Field(False, strict=True)
    water_id: Key | None = None
    water_type: Literal["LAKE", "RESERVOIR", "OTHER"] | None = None
    city_code: Key | None = None
    province_code: Key | None = None
    confirmed: set[Literal["water_id", "water_type", "city_code", "province_code"]] = Field(
        default_factory=set
    )
    measure_state: Literal["CONFIRMED", "ESTIMATED"] = "CONFIRMED"

    @field_validator("local_day", mode="before")
    @classmethod
    def canonical_day(cls, value):
        if value is None or type(value) is date:
            return value
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError("expected a local YYYY-MM-DD date")
        return date.fromisoformat(value)

    @model_validator(mode="after")
    def valid(self):
        if self.time_confirmed and (
            not self.local_day
            or self.precision == "UNKNOWN"
            or len(self.local_time or "") != {"DAY": 0, "MINUTE": 5, "SECOND": 8}[self.precision]
        ):
            raise ValueError("confirmed time needs matching local precision")
        if self.species_key and self.species_key not in SPECIES:
            raise ValueError("unknown species")
        if self.species_state == "CONFIRMED" and not self.species_key:
            raise ValueError("missing confirmed species")
        return self


def decimal_value(value, info):
    if value is None:
        return None
    exact(value, "cm" if info.field_name == "length_cm" else "kg")
    return Decimal(str(value)).normalize()


class Create(legacy.CatchCreate):
    op_id: Key | None = None
    origin: Literal["LIVE", "BACKFILL", "IMPORT"] | None = None
    evidence: Evidence | None = None
    installation_id: Key | None = None
    import_id: Key | None = None
    length_cm: Decimal | None = None
    weight_kg: Decimal | None = None
    _check = field_validator("length_cm", "weight_kg", mode="before")(decimal_value)

    @model_validator(mode="after")
    def valid(self):
        if (self.origin or self.evidence or self.installation_id or self.import_id) and not self.op_id:
            raise ValueError("extension needs op_id")
        if self.origin == "IMPORT":
            if not self.import_id or not self.client_record_id:
                raise ValueError("verified source required")
        elif self.import_id:
            raise ValueError("unexpected import_id")
        return self


class Receipt(legacy.CatchCreateResponse):
    revision: int
    commit_seq: int
    group_id: str
    achievement_state: str


class Operation(Strict):
    op_id: Key


class Update(Operation):
    base_revision: int = Field(ge=1)


class Fields(Strict):
    species_id: Key | None = None
    species_name: str | None = Field(None, min_length=1, max_length=128)
    story: str | None = Field(None, max_length=4096)
    location: str | None = Field(None, max_length=512)
    length_cm: Decimal | None = None
    weight_kg: Decimal | None = None
    evidence: Evidence | None = None
    _check = field_validator("length_cm", "weight_kg", mode="before")(decimal_value)

    @model_validator(mode="after")
    def valid(self):
        if not self.model_fields_set:
            raise ValueError("no changes")
        if self.model_fields_set & {"species_id", "species_name"} and not (
            self.species_id and self.species_name and self.species_name.strip()
        ):
            raise ValueError("species id and name required together")
        return self


class Patch(Update):
    changed_fields: Fields


def request_hash(kind, body, cid=None):
    data = body.model_dump(mode="json", exclude_unset=True) if body else {}
    evidence = data.get("evidence") or data.get("changed_fields", {}).get("evidence")
    if evidence and "confirmed" in evidence:
        evidence["confirmed"].sort()
    return digest([kind, cid, data])


def normalize(row, data, ev, provided):
    ev = ev or Evidence()
    if ev.species_key and row.species_id != ev.species_key:
        raise HTTPException(422, "SPECIES_MISMATCH")
    species = row.species_id if row.species_id in SPECIES and ev.species_state != "PENDING" else None
    data.update(
        species=species,
        catalog=VERSION,
        local_day=ev.local_day.isoformat() if ev.time_confirmed else None,
        local_time=ev.local_time if ev.time_confirmed else None,
        offset_min=ev.offset_min if ev.time_confirmed else None,
        evidence=ev.model_dump(mode="json"),
    )
    for name, key in (
        ("water_id", "water"),
        ("water_type", "water_type"),
        ("city_code", "city"),
        ("province_code", "province"),
    ):
        data[key] = getattr(ev, name) if name in ev.confirmed else None
    for field, out, unit in (("length_cm", "cm", "cm"), ("weight_kg", "g", "kg")):
        value = provided.get(field, getattr(row, field))
        sources = data.setdefault("measures", {})
        if field in provided:
            sources[field] = "TOP_LEVEL" if value is not None else "CLEARED"
        elif field not in sources:
            if data.get("origin") == "HISTORY":
                sources[field] = "HISTORY" if data.get(out) is not None else "UNKNOWN"
            else:
                sources[field] = "LEGACY" if data.get("legacy_confirmed") else "UNKNOWN"
        if sources[field] == "UNKNOWN":
            value = None
        try:
            data[out] = exact(value, unit) if ev.measure_state == "CONFIRMED" else None
        except ValueError as exc:
            raise HTTPException(422, "INVALID_MEASUREMENT") from exc
    return data


def receipt(row, entry, a):
    if row.deleted_at:
        raise HTTPException(410, "DELETED")
    return Receipt(
        saved=True,
        catch_id=row.id,
        catch=legacy._catch_out(row),
        revision=entry.delta["fact"]["revision"],
        commit_seq=entry.seq,
        group_id=entry.group_id,
        achievement_state="PROCESSING" if entry.seq > a.computed else "COMPUTED",
    )


def owned(db, owner, cid):
    row = db.scalar(
        select(FishCatch).where(FishCatch.user_id == owner, FishCatch.id == cid).with_for_update()
    )
    if row is None:
        raise HTTPException(404, "NOT_FOUND")
    return row


def binding(db, owner, payload):
    if payload.origin != "IMPORT":
        if (
            payload.client_record_id
            and payload.client_record_id.startswith("guest_")
            and one(
                db,
                "SELECT 1 FROM ac.guest WHERE source=:src AND owner<>:owner LIMIT 1",
                owner=owner,
                src=payload.client_record_id,
            )
        ):
            raise HTTPException(404, "SOURCE_NOT_VERIFIED")
        return None
    verified = one(
        db,
        "SELECT * FROM ac.guest WHERE owner=:owner AND import_id=:op AND source=:src FOR UPDATE",
        owner=owner,
        op=payload.import_id,
        src=payload.client_record_id,
    )
    if not verified:
        raise HTTPException(404, "SOURCE_NOT_VERIFIED")
    return verified


@routes.post("", response_model=Receipt)
def create(payload: Create, request: Request, user: User, db: Db):
    a = lock(db, user.id)
    h = request_hash("CREATE", payload)
    existing = replay(db, user.id, payload.op_id, h)
    if existing:
        return receipt(owned(db, user.id, existing.id), existing, a)
    guest = binding(db, user.id, payload)
    if payload.client_record_id:
        prior = one(
            db,
            """SELECT c.* FROM ac.change c JOIN ac.identity m ON c.owner=m.owner AND c.id=m.id
          WHERE c.owner=:owner AND m.namespace='client' AND m.source=:key ORDER BY c.seq LIMIT 1""",
            owner=user.id,
            key=payload.client_record_id,
        )
        if prior and (payload.op_id or prior.op_id):
            if prior.digest != h:
                raise HTTPException(409, "CLIENT_RECORD_CONFLICT")
            return receipt(owned(db, user.id, prior.id), prior, a)
    first_save = False
    if not a.first_day:
        # Opening an empty journal is not a first save. A historical or imported archive
        # has no provable first day and must not be anchored to a later local save.
        prior_catch = db.scalar(select(FishCatch.id).where(FishCatch.user_id == user.id).limit(1))
        if prior_catch and not one(db, "SELECT 1 FROM ac.fact WHERE owner=:owner LIMIT 1", owner=user.id):
            raise HTTPException(409, "HISTORY_REQUIRED")
        first_save = not prior_catch and not guest
    legacy_payload = legacy.CatchCreate(
        **payload.model_dump(include=set(legacy.CatchCreate.model_fields), exclude_unset=True)
    )
    entry = None

    def journal(row, blob):
        nonlocal entry
        if guest and not valid_media(blob, row):
            raise HTTPException(422, "MEDIA_UNAVAILABLE")
        origin = payload.origin or "LEGACY"
        data = dict(
            id=row.id,
            revision=1,
            seq=a.head + 1,
            active=True,
            origin=origin,
            legacy_confirmed=(payload.classifier_result or {}).get("measure_confirmed") is True,
        )
        normalize(row, data, payload.evidence, payload.model_dump(exclude_unset=True))
        actor = (
            digest([request.headers.get("authorization"), payload.installation_id])
            if payload.installation_id
            else None
        )
        extra = {"anchor": utcnow().astimezone(LOCAL).date().isoformat()} if first_save else {}
        entry = append(
            db, a, "CREATE", h, row=row, data=data, op_id=payload.op_id, actor=actor, extra=extra
        )
        if guest:
            if guest.id and guest.id != row.id:
                raise HTTPException(409, "SOURCE_ALREADY_BOUND")
            execute(
                db,
                "UPDATE ac.guest SET id=:id WHERE owner=:owner AND import_id=:op AND source=:source",
                owner=user.id,
                op=payload.import_id,
                id=row.id,
                source=guest.source,
            )
            execute(
                db,
                "INSERT INTO ac.identity VALUES(:owner,:namespace,:source,:id)",
                owner=user.id,
                namespace="guest:" + guest.archive_id,
                source=guest.source,
                id=row.id,
            )

    out = legacy._create_catch(legacy_payload, user, db, on_insert=journal)
    if not entry:
        entry = one(
            db,
            "SELECT * FROM ac.change WHERE owner=:owner AND id=:cid ORDER BY seq LIMIT 1",
            owner=user.id,
            cid=out.catch_id,
        )
        if not entry or (payload.op_id and entry.digest != h):
            raise HTTPException(409, "CLIENT_RECORD_CONFLICT")
    return receipt(db.get(FishCatch, out.catch_id), entry, a)


@routes.get("/capabilities")
def capabilities(user: User, db: Db):
    base = legacy.catch_capabilities(user)
    result = base.model_dump()
    if base.idempotency_keys and one(db, "SELECT version FROM ac.version").version == 1:
        result["achievements"] = {
            "version": 1,
            "rules": VERSION,
            "edit": True,
            "restore": True,
            "restore_days": DAYS,
            "sync": True,
            "import": bool(one(db, "SELECT 1 FROM ac.guest WHERE owner=:owner LIMIT 1", owner=user.id)),
        }
    return result


def valid_media(blob, row):
    # Restore and verified import require size metadata as well as the original binding.
    size = getattr(blob, "size", None)
    return blob.name == row.image_object_name and type(size) is int and 0 < size <= legacy.MAX_IMAGE_BYTES


def mutate(db, user, cid, kind, body):
    a = lock(db, user.id)
    h = request_hash(kind, body, cid)
    op = body.op_id if body else None
    previous = replay(db, user.id, op, h)
    row = owned(db, user.id, cid)
    if previous:
        return receipt(row, previous, a) if kind != "DELETE" else None
    if row.deleted_at and kind == "DELETE":
        return None
    if row.deleted_at and kind != "RESTORE":
        raise HTTPException(409, "DELETED")
    item = one(db, "SELECT * FROM ac.fact WHERE owner=:owner AND id=:id", owner=user.id, id=cid)
    if not item:
        raise HTTPException(409, "HISTORY_REQUIRED")
    if body and body.base_revision != item.revision:
        raise HTTPException(409, dict(code="REVISION_CONFLICT", revision=item.revision))
    data = item.data
    if kind == "DELETE":
        if row.bside_status == "GENERATING":
            raise HTTPException(409, "B 面任务尚未结束")
        row.deleted_at = utcnow()
    elif kind == "RESTORE":
        if not row.deleted_at:
            raise HTTPException(409, "NOT_DELETED")
        if utcnow() - row.deleted_at > timedelta(days=DAYS):
            raise HTTPException(410, "RESTORE_EXPIRED")
        _, blob = legacy._find_uploaded_blob(
            user, legacy._safe_upload_id(PurePosixPath(row.image_object_name).stem)
        )
        if not valid_media(blob, row):
            raise HTTPException(410, "MEDIA_UNAVAILABLE")
        row.deleted_at = None
    else:
        patch = body.changed_fields
        fields = patch.model_dump(exclude_unset=True)
        if not row.metadata_version:
            previous = legacy._catch_out(row)
            for name in ("story", "location", "length_cm", "weight_kg"):
                setattr(row, name, getattr(previous, name))
            row.metadata_version = 1
        for key, value in fields.items():
            if key != "evidence":
                setattr(row, key, float(value) if isinstance(value, Decimal) else value)
        ev = data.get("evidence", {})
        if "species_id" in fields:
            ev["species_key"] = None
            ev["species_state"] = None
        if "evidence" in fields:
            ev = ev | fields["evidence"] if fields["evidence"] is not None else {}
        try:
            updated = Evidence.model_validate(ev)
        except ValueError as exc:
            raise HTTPException(422, "INVALID_EVIDENCE") from exc
        normalize(row, data, updated, fields)
    data["revision"] += 1
    data["active"] = row.deleted_at is None
    entry = append(db, a, kind, h, row=row, data=data, op_id=op)
    db.commit()
    return receipt(row, entry, a) if kind != "DELETE" else None


@routes.patch("/{catch_id}", response_model=Receipt)
def edit(catch_id: str, body: Patch, user: User, db: Db):
    return mutate(db, user, catch_id, "PATCH", body)


@routes.delete("/{catch_id}", status_code=204)
def delete(catch_id: str, user: User, db: Db, body: Update | None = None):
    mutate(db, user, catch_id, "DELETE", body)
    return Response(status_code=204)


@routes.post("/{catch_id}/restore", response_model=Receipt)
def restore(catch_id: str, body: Update, user: User, db: Db):
    return mutate(db, user, catch_id, "RESTORE", body)


@sync.post("/journal-open")
def journal_open(body: Operation, user: User, db: Db):
    a = lock(db, user.id)
    h = request_hash("OPEN", body)
    entry = replay(db, user.id, body.op_id, h)
    if not entry:
        entry = append(
            db,
            a,
            "OPEN",
            h,
            op_id=body.op_id,
            extra={"opened": utcnow().astimezone(LOCAL).date().isoformat()},
        )
        db.commit()
    return dict(commit_seq=entry.seq, group_id=entry.group_id)


def laboratory_router(engine):
    if not isolated(engine) or os.getenv("AC_API") != "1":
        raise RuntimeError("AC routes are restricted to a disconnected lab")
    router = APIRouter()
    router.include_router(routes)
    router.include_router(sync)
    replaced = {legacy.create_catch, legacy.delete_catch, legacy.catch_capabilities}
    router.include_router(
        APIRouter(routes=[r for r in legacy.router.routes if r.endpoint not in replaced])
    )
    return router
