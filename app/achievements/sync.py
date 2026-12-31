"""Read immutable snapshots and complete result transactions, bound to the authenticated archive."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.auth_api import get_current_user
from app.db import get_db
from app.models import AppUser
from .engine import VERSION, ordered
from .store import append, digest, encode, execute, lock, one, replay
from .worker import advance_profile, eligible, finish

sync = APIRouter(prefix="/api/v1/achievements", tags=["achievements"])
User = Annotated[AppUser, Depends(get_current_user)]
Db = Annotated[Session, Depends(get_db)]
Limit = Annotated[int, Query(ge=1, le=200)]
Key = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")]


def watermark(a):
    return dict(
        epoch=a.epoch, generation=a.generation, head_seq=a.head, computed_seq=a.computed, rules=VERSION
    )


def active_state(db, a):
    if a.privacy_seq > a.computed:
        raise HTTPException(409, "DELETION_PROCESSING")
    return one(
        db,
        "SELECT state FROM ac.generation WHERE owner=:owner AND generation=:gen",
        owner=a.owner,
        gen=a.generation,
    ).state


def make_cursor(db, a, seq, snapshot=None):
    return one(
        db,
        """INSERT INTO ac.cursor(owner,generation,result_seq,privacy_seq,snapshot)
        VALUES(:owner,:gen,:seq,:privacy,CAST(:data AS jsonb)) RETURNING token""",
        owner=a.owner,
        gen=a.generation,
        seq=seq,
        privacy=a.privacy_seq,
        data=encode(snapshot) if snapshot is not None else None,
    ).token


def resolve(db, a, token, *, snapshot=False):
    record = one(
        db,
        """SELECT * FROM ac.cursor WHERE owner=:owner AND generation=:gen AND token=:token AND expires>now()""",
        owner=a.owner,
        gen=a.generation,
        token=token,
    )
    if not record or (snapshot and (record.snapshot is None or record.privacy_seq != a.privacy_seq)):
        raise HTTPException(410, "CURSOR_EXPIRED")
    return record


@sync.get("/snapshot")
def snapshot(
    user: User, db: Db, snapshot_id: str | None = None, offset: int = Query(0, ge=0), limit: Limit = 100
):
    a = lock(db, user.id)
    if snapshot_id:
        pinned = resolve(db, a, snapshot_id, snapshot=True).snapshot
    else:
        if offset:
            raise HTTPException(422, "SNAPSHOT_REQUIRED")
        state = active_state(db, a)
        records = [
            v
            for group in state.get("entities", {}).values()
            for v in group.values()
            if v["state"] == "ACTIVE"
        ]
        records.extend(
            dict(type="catch", id=k, revision=v["revision"], state="ACTIVE" if v["active"] else "DELETED")
            for k, v in state.get("facts", {}).items()
        )
        pinned = watermark(a) | dict(
            profile_revision=a.profile_revision,
            representative=a.representative,
            records=sorted(records, key=lambda r: (r["type"], r["id"])),
        )
        snapshot_id = make_cursor(db, a, a.result_seq, pinned)
        db.commit()
    records = pinned.pop("records")
    if offset > len(records):
        raise HTTPException(422, "OFFSET_OUT_OF_RANGE")
    complete = offset + limit >= len(records)
    return pinned | dict(
        snapshot_id=snapshot_id,
        complete=complete,
        records=records[offset : offset + limit],
        cursor=snapshot_id if complete else None,
        next_offset=None if complete else offset + limit,
    )


@sync.get("/changes")
def changes(user: User, db: Db, cursor: str, limit: Limit = 50):
    a = lock(db, user.id)
    point = resolve(db, a, cursor)
    if a.privacy_seq > a.computed:
        raise HTTPException(409, "DELETION_PROCESSING")
    batches = [
        dict(row)
        for row in execute(
            db,
            """SELECT result_seq,source_seq,records FROM ac.result
        WHERE owner=:owner AND generation=:gen AND result_seq>:seq ORDER BY result_seq LIMIT :count""",
            owner=user.id,
            gen=a.generation,
            seq=point.result_seq,
            count=limit,
        ).mappings()
    ]
    if [r["result_seq"] for r in batches] != list(
        range(point.result_seq + 1, min(a.result_seq, point.result_seq + limit) + 1)
    ):
        raise HTTPException(410, "CURSOR_EXPIRED")
    if a.privacy_seq:
        # Do not leak a deleted catch through an old work/event while paging to the tombstone.
        deleted = {
            r.id
            for r in execute(
                db, "SELECT id FROM ac.fact WHERE owner=:owner AND NOT active", owner=user.id
            )
        }
        for batch in batches:
            for i, record in enumerate(batch["records"]):
                refs = set(record.get("refs", []) + record.get("first", []) + record.get("current", []))
                if (
                    refs & deleted
                    or record.get("catch_id") in deleted
                    or (record["type"] == "card" and record["id"] in deleted)
                ):
                    batch["records"][i] = dict(
                        type=record["type"], id=record["id"], revision=record["revision"], state="INVALID"
                    )
    last = batches[-1]["result_seq"] if batches else point.result_seq
    token = make_cursor(db, a, last) if batches else cursor
    db.commit()
    return watermark(a) | dict(batches=batches, next_cursor=token, has_more=last < a.result_seq)


def group_entry(db, owner, gid):
    record = one(
        db,
        """SELECT c.*,d.presentation,d.claimed_at,d.seen_at,
      c.created_at>clock_timestamp()-interval '15 seconds'
      AND EXISTS (SELECT 1 FROM ac.fact f WHERE f.owner=c.owner AND f.id=c.id AND f.last_seq=c.seq AND f.active)
       AS fresh
      FROM ac.change c LEFT JOIN ac.delivery d USING(owner,group_id)
      WHERE c.owner=:owner AND c.group_id=:gid""",
        owner=owner,
        gid=gid,
    )
    if not record:
        raise HTTPException(404, "NOT_FOUND")
    return record


def presentation(a, entry, state):
    result = watermark(a) | dict(group_id=entry.group_id, commit_seq=entry.seq, catch_id=entry.id)
    if not entry.presentation:
        return result | dict(state="PROCESSING")
    stored = entry.presentation
    entities = state.get("entities", {})
    source = entities.get("event", {})
    events = [
        source[k]
        for k in stored["event_ids"]
        if k in source and source[k]["state"] == "ACTIVE" and source[k]["catch_id"] in (entry.id, None)
    ]
    card = entities.get("card", {}).get(entry.id, {})
    now = ordered({e["code"] for e in events})
    live = (
        stored["live"]
        and entry.fresh
        and not entry.claimed_at
        and not entry.seen_at
        and now
        and now[0] == stored["primary"]
    )
    return result | dict(
        state="READY" if live else "SILENT",
        mode=stored["mode"],
        primary=now[0] if now else None,
        summary=now[1:3],
        highest=stored["highest"],
        card=card.get("code"),
        events=events,
        representative_changed=stored["representative_changed"],
    )


@sync.get("/groups/{group_id}")
def group(group_id: str, user: User, db: Db):
    a = lock(db, user.id)
    entry = group_entry(db, user.id, group_id)
    return presentation(a, entry, active_state(db, a))


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    consumption_id: Key
    installation_id: Key


@sync.post("/groups/{group_id}/claim")
def claim(group_id: str, body: Claim, request: Request, user: User, db: Db):
    a = lock(db, user.id)
    entry = group_entry(db, user.id, group_id)
    actor = digest([request.headers.get("authorization"), body.installation_id])
    view = presentation(a, entry, active_state(db, a))
    if actor != entry.actor or view["state"] != "READY":
        return {"granted": False}
    if one(
        db,
        "SELECT 1 FROM ac.delivery WHERE owner=:owner AND consumption_id=:cid",
        owner=user.id,
        cid=body.consumption_id,
    ):
        return {"granted": False}
    granted = execute(
        db,
        """UPDATE ac.delivery SET claimed_at=clock_timestamp(),consumption_id=:cid
        WHERE owner=:owner AND group_id=:gid AND claimed_at IS NULL AND seen_at IS NULL""",
        owner=user.id,
        gid=group_id,
        cid=body.consumption_id,
    ).rowcount
    db.commit()
    return {"granted": bool(granted)}


@sync.post("/groups/{group_id}/seen")
def seen(group_id: str, user: User, db: Db):
    lock(db, user.id)
    entry = group_entry(db, user.id, group_id)
    if not entry.presentation:
        raise HTTPException(409, "PROCESSING")
    execute(
        db,
        "UPDATE ac.delivery SET seen_at=coalesce(seen_at,now()) WHERE owner=:owner AND group_id=:gid",
        owner=user.id,
        gid=group_id,
    )
    db.commit()
    return {"seen": True}


class Representative(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slot_key: str | None = Field(max_length=160)
    variant_key: Key | None = None
    profile_revision: int = Field(ge=0)
    op_id: Key


@sync.put("/representative")
def representative(body: Representative, user: User, db: Db):
    a = lock(db, user.id)
    h = digest(["PROFILE", body.model_dump()])
    prior = replay(db, user.id, body.op_id, h)
    if prior:
        return prior.delta["receipt"]
    if body.profile_revision != a.profile_revision:
        raise HTTPException(409, dict(code="REVISION_CONFLICT", profile_revision=a.profile_revision))
    if a.computed != a.head:
        raise HTTPException(409, "PROCESSING")
    choice = body.model_dump(include={"slot_key", "variant_key"}) if body.slot_key else None
    if (choice and not eligible(active_state(db, a), choice)) or (not choice and body.variant_key):
        raise HTTPException(422, "NOT_OWNED")
    receipt = dict(profile_revision=a.profile_revision + 1, representative=choice)
    entry = append(db, a, "PROFILE", h, op_id=body.op_id, extra={"receipt": receipt})
    execute(
        db,
        "UPDATE ac.archive SET representative=CAST(:body AS jsonb),profile_revision=profile_revision+1 WHERE owner=:owner",
        owner=user.id,
        body=encode(choice) if choice else None,
    )
    advance_profile(db, user.id, a.generation, entry.seq)
    display = dict(mode="PROFILE", live=False, event_ids=[], highest={}, representative_changed=True)
    finish(
        db,
        user.id,
        a.generation,
        entry.seq,
        entry.group_id,
        display,
        [
            dict(
                type="profile",
                id="representative",
                revision=a.profile_revision + 1,
                representative=choice,
            )
        ],
    )
    db.commit()
    return receipt
