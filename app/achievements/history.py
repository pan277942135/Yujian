"""Explicit migration, replay and reversible read-pointer changes for AC lab."""

import uuid
from collections import Counter

from sqlalchemy import select

from app.models import AppUser, FishCatch
from .engine import VERSION, SPECIES, exact
from .store import append, archive, digest, execute, install, lock, one, require_lab
from .worker import consume, eligible


def historical_fact(row, seq):
    from app.catches_api import _legacy_classifier_result

    legacy = _legacy_classifier_result(row)
    gaps = ["UNCONFIRMED_TIME", "NO_ORIGINAL_OPERATION"]
    species = row.species_id if row.species_id in SPECIES else None
    if not species:
        gaps.append("PENDING_SPECIES")

    def measure(column, unit):
        value = getattr(row, column)
        if value is None and legacy.get("measure_confirmed") is True:
            value = legacy.get(column)
        try:
            return exact(value, unit)
        except ValueError:
            gaps.append("UNVERIFIED_" + column.upper())
            return None

    return dict(
        id=row.id,
        seq=seq,
        revision=1,
        active=row.deleted_at is None,
        origin="HISTORY",
        species=species,
        cm=measure("length_cm", "cm"),
        g=measure("weight_kg", "kg"),
        gaps=gaps,
        catalog=VERSION,
    )


def seed_owner(db, owner, *, apply=False, batch=100):
    """One owner per transaction. Hold the same user lock as saves until the cut is durable."""
    require_lab(db)
    if not 1 <= batch <= 1000:
        raise ValueError("batch")
    if apply:
        a = lock(db, owner)
    after = ""
    gaps = Counter()
    count = 0
    while True:
        rows = list(
            db.scalars(
                select(FishCatch)
                .where(FishCatch.user_id == owner, FishCatch.id > after)
                .order_by(FishCatch.id)
                .limit(batch)
            )
        )
        if not rows:
            break
        for row in rows:
            after = row.id
            if apply and one(
                db, "SELECT id FROM ac.fact WHERE owner=:owner AND id=:id", owner=owner, id=row.id
            ):
                continue
            data = historical_fact(row, a.head + 1 if apply else count + 1)
            gaps.update(data["gaps"])
            if apply:
                append(db, a, "HISTORY", digest(data), row=row, data=data)
                a = archive(db, owner)
            count += 1
    if apply and count:
        execute(
            db,
            "UPDATE ac.generation SET snapshot_seq=:head WHERE owner=:owner AND generation=:gen",
            owner=owner,
            head=a.head,
            gen=a.generation,
        )
    return dict(count=count, gaps=dict(gaps))


def begin_shadow(db, owner):
    a = lock(db, owner)
    pending = one(
        db, "SELECT generation FROM ac.generation WHERE owner=:owner AND status='BUILDING'", owner=owner
    )
    if pending:
        return pending.generation
    gen = str(uuid.uuid4())
    execute(
        db,
        "INSERT INTO ac.generation(owner,generation,version,snapshot_seq,status) VALUES(:owner,:gen,:version,:head,'BUILDING')",
        owner=owner,
        gen=gen,
        version=VERSION,
        head=a.head,
    )
    return gen


def switch(db, owner, generation):
    """Rollback uses this same function after replaying into the retained generation."""
    a = lock(db, owner)
    if generation == a.generation:
        return False
    current = one(
        db,
        "SELECT * FROM ac.generation WHERE owner=:owner AND generation=:gen",
        owner=owner,
        gen=a.generation,
    )
    target = one(
        db,
        "SELECT * FROM ac.generation WHERE owner=:owner AND generation=:gen",
        owner=owner,
        gen=generation,
    )
    if not target or target.version != VERSION or target.applied != a.head or a.computed != a.head:
        raise RuntimeError("catch up first")
    if current.state != target.state or (
        a.representative and not eligible(target.state, a.representative)
    ):
        raise RuntimeError("projection mismatch")
    ids = {
        r.id: r.deleted_at is None
        for r in execute(db, "SELECT id,deleted_at FROM fish_catches WHERE user_id=:owner", owner=owner)
    }
    if ids != {k: v["active"] for k, v in target.state.get("facts", {}).items()}:
        raise RuntimeError("catch mismatch")
    execute(
        db,
        "UPDATE ac.generation SET status='RETAINED' WHERE owner=:owner AND generation=:gen",
        owner=owner,
        gen=a.generation,
    )
    execute(
        db,
        "UPDATE ac.generation SET status='ACTIVE' WHERE owner=:owner AND generation=:gen",
        owner=owner,
        gen=generation,
    )
    execute(db, "UPDATE ac.archive SET generation=:gen WHERE owner=:owner", owner=owner, gen=generation)
    execute(db, "DELETE FROM ac.cursor WHERE owner=:owner", owner=owner)
    return True


def drain(session, owner, *, shadow=None):
    count = 0
    while True:
        with session.begin() as db:
            if not consume(db, owner, shadow=shadow):
                return count
        count += 1


def migrate(session, *, apply=False):
    with session.begin() as db:
        install(db, apply=apply)
        owners = list(db.scalars(select(AppUser.id).order_by(AppUser.id)))
    for owner in owners:
        with session.begin() as db:
            report = seed_owner(db, owner, apply=apply)
        yield report


if __name__ == "__main__":
    import argparse
    from app.db import SessionLocal, engine
    from .store import isolated

    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--consume", action="store_true")
    args = parser.parse_args()
    if not isolated(engine):
        raise SystemExit("isolated lab required")
    if args.consume:
        with SessionLocal.begin() as db:
            require_lab(db)
            owners = [r.owner for r in execute(db, "SELECT owner FROM ac.archive WHERE computed<head")]
        errors = 0
        for owner in owners:
            try:
                drain(SessionLocal, owner)
            except Exception as exc:
                errors += 1
                print("paused", type(exc).__name__)
        raise SystemExit(int(errors > 0))
    for report in migrate(SessionLocal, apply=args.apply):
        print(report)
