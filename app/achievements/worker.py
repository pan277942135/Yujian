"""One committed prefix per transaction. The catch table is never read here."""

import os
from collections import defaultdict

from .engine import DEPENDENCIES, FAMILIES, VERSION, affected, evaluate, operation_proof, ordered
from .store import archive, execute, one, encode, publish, require_lab


def projection(state, entry, epoch):
    delta = entry.delta
    facts = state.setdefault("facts", {})
    row = delta.get("fact")
    before = facts.get(row["id"]) if row else None
    families = affected(before, row, delta)
    if row:
        # The immutable change has all provenance. Keep only evaluator inputs in the checkpoint.
        fields = {"id", "revision", "active", "origin", "seq", *DEPENDENCIES}
        facts[row["id"]] = {k: v for k, v in row.items() if k in fields and v is not None}
    for name in ("anchor", "opened"):
        if name in delta:
            state[name] = delta[name]
    proofs = state.setdefault("proofs", {})
    previous = state.get("entities", {})
    events = previous.get("event", {})

    def replay():
        changed = set().union(*(FAMILIES[k] for k in families))
        retained = {
            k: v for k, v in events.items() if v["state"] == "ACTIVE" and v["code"] not in changed
        }
        return retained | evaluate(
            epoch,
            facts,
            proofs=proofs,
            anchor=state.get("anchor"),
            opened=state.get("opened"),
            families=families,
        )

    active = replay()
    if entry.kind == "CREATE":
        proof = operation_proof(row, active, events, facts)
        if proof:
            proofs[row["id"]] = proof
            active = replay()
    entities = {"event": active, "slot": {}, "work": {}, "card": {}}
    groups = defaultdict(list)
    cards = defaultdict(list)
    new = []
    for key, e in active.items():
        if key not in events:
            new.append(e)
        if e["slot"]:
            groups[e["slot"]].append(e)
        if e["catch_id"] and not e["details"].get("limited"):
            cards[e["catch_id"]].append(e["code"])
        work = e["work"]
        if work:
            history = any(facts[k]["origin"] == "HISTORY" for k in e["refs"])
            first = state.setdefault("editions", {}).setdefault(work, [] if history else e["refs"])
            entities["work"][work] = {
                "first": [k for k in first if facts[k]["active"]],
                "current": e["refs"],
                "edition": "ORIGINAL" if first else "HISTORY",
            }
    for slot, items in groups.items():
        entities["slot"][slot] = {
            "count": len(items),
            "variants": sorted({e["variant"] for e in items if e["variant"]}),
            "tier": max((e["tier"] or 0) for e in items),
        }
    for cid, codes in cards.items():
        chosen = ordered(codes, True)
        if chosen:
            entities["card"][cid] = {"code": chosen[0]}
    changes = []
    for kind, values in entities.items():
        prior = previous.get(kind, {})
        for key in prior.keys() | values.keys():
            old = prior.get(key, {})
            if key not in values:
                if old["state"] == "INVALID":
                    values[key] = old
                    continue
                base = {
                    k: old[k] for k in ("code", "family", "scope", "occurrence", "event_id") if k in old
                }
                item = base | {"state": "INVALID", "reason": "SOURCE_CHANGED"}
            else:
                item = values[key] | {"state": "ACTIVE"}
            if kind == "event" and key in values:
                item["group_id"] = old.get("group_id", entry.group_id)
                item["sources"] = [facts[k]["revision"] for k in item["refs"]]
            item.update(type=kind, id=key, revision=old.get("revision", 0))
            if old != item:
                item["revision"] += 1
                changes.append(item)
            values[key] = item
    if row:
        changes.append(
            dict(
                type="catch",
                id=row["id"],
                revision=row["revision"],
                state="ACTIVE" if row["active"] else "DELETED",
            )
        )
    state["entities"] = entities
    fresh = [e for e in new if e["catch_id"] == entry.id or e["code"] in ("A01", "D05")]
    main = ordered({e["code"] for e in fresh})
    presentation = dict(
        event_ids=[e["event_id"] for e in fresh],
        primary=next(iter(main), None),
        summary=main[1:3],
        mode=row["origin"] if entry.kind == "CREATE" else entry.kind,
        highest={
            code: max(e["tier"] for e in fresh if e["code"] == code)
            for code in ("B05", "B06", "D05")
            if any(e["code"] == code for e in fresh)
        },
    )
    presentation["live"] = bool(
        entry.actor and entry.kind == "CREATE" and row["origin"] == "LIVE" and main
    )
    return changes, presentation


def eligible(state, choice):
    slot = choice["slot_key"]
    item = state.get("entities", {}).get("slot", {}).get(slot)
    if not item or item["state"] != "ACTIVE":
        return False
    variant = choice.get("variant_key")
    return variant in item["variants"] if slot == "E05" or variant else True


def materialize(db, owner, gen, changes):
    for e in changes:
        if e["type"] != "event":
            continue
        params = dict(owner=owner, gen=gen, key=e["id"])
        execute(
            db,
            """INSERT INTO ac.event(owner,generation,event_id,family,scope,occurrence,id,revision,data)
           VALUES(:owner,:gen,:key,:family,CAST(:scope AS jsonb),CAST(:occ AS jsonb),:cid,:revision,CAST(:data AS jsonb))
           ON CONFLICT(owner,generation,event_id) DO UPDATE SET id=excluded.id,revision=excluded.revision,data=excluded.data""",
            **params,
            family=e["family"],
            scope=encode(e["scope"]),
            occ=encode(e["occurrence"]),
            cid=e.get("catch_id"),
            revision=e["revision"],
            data=encode(e),
        )
        execute(
            db,
            "DELETE FROM ac.evidence WHERE owner=:owner AND generation=:gen AND event_id=:key",
            **params,
        )
        if e.get("refs"):
            roles = {
                "E07": ["current", "last_day", "old_record", "old_record"],
                "E05": ["current", "old_length", "old_weight"],
                "D06": ["last_day", "return"],
                "C08": ["last_day", "return"],
            }.get(e["code"], [])
            evidence = [
                [cid, rev, roles[i] if i < len(roles) else "source"]
                for i, (cid, rev) in enumerate(zip(e["refs"], e["sources"]))
            ]
            execute(
                db,
                """INSERT INTO ac.evidence SELECT :owner,:gen,:key,ord,value->>0,
                CAST(value->>1 AS bigint),value->>2 FROM jsonb_array_elements(CAST(:refs AS jsonb)) WITH ORDINALITY AS t(value,ord)""",
                **params,
                refs=encode(evidence),
            )


def consume(db, owner, *, shadow=None):
    if os.getenv("AC_WORKER") != "1":
        raise RuntimeError("AC worker disabled")
    require_lab(db)
    a = archive(db, owner)
    gen = shadow or a.generation
    target = one(
        db,
        "SELECT * FROM ac.generation WHERE owner=:owner AND generation=:gen FOR UPDATE",
        owner=owner,
        gen=gen,
    )
    if (
        target.version != VERSION
        or (shadow and shadow == a.generation)
        or (not shadow and target.applied != a.computed)
    ):
        raise RuntimeError("generation mismatch")
    if target.applied == a.head:
        return False
    seq = target.applied + 1
    change = one(db, "SELECT * FROM ac.change WHERE owner=:owner AND seq=:seq", owner=owner, seq=seq)
    if not change:
        raise RuntimeError("missing next sequence")
    if change.kind == "PROFILE":
        if not shadow:
            raise RuntimeError("profile operation missing synchronous checkpoint")
        advance_profile(db, owner, gen, seq)
        return True
    changes, display = projection(target.state, change, a.epoch)
    materialize(db, owner, gen, changes)
    execute(
        db,
        "UPDATE ac.generation SET state=CAST(:state AS jsonb),applied=:seq WHERE owner=:owner AND generation=:gen",
        state=encode(target.state),
        seq=seq,
        owner=owner,
        gen=gen,
    )
    if not shadow:
        display["representative_changed"] = False
        if a.representative and not eligible(target.state, a.representative):
            execute(
                db,
                "UPDATE ac.archive SET representative=NULL,profile_revision=profile_revision+1 WHERE owner=:owner",
                owner=owner,
            )
            changes.append(
                dict(
                    type="profile",
                    id="representative",
                    revision=a.profile_revision + 1,
                    representative=None,
                )
            )
            display["representative_changed"] = True
        finish(db, owner, gen, seq, change.group_id, display, changes)
    return True


def advance_profile(db, owner, gen, seq):
    if (
        execute(
            db,
            """UPDATE ac.generation SET applied=:seq WHERE owner=:owner AND generation=:gen
                     AND applied=:prior AND version=:version""",
            owner=owner,
            gen=gen,
            seq=seq,
            prior=seq - 1,
            version=VERSION,
        ).rowcount
        != 1
    ):
        raise RuntimeError("profile checkpoint mismatch")


def finish(db, owner, gen, seq, gid, display, changes):
    """Publish a single atomic batch and its watermark, including synchronous selections."""
    execute(
        db,
        "INSERT INTO ac.delivery(owner,group_id,presentation) VALUES(:owner,:gid,CAST(:body AS jsonb))",
        owner=owner,
        gid=gid,
        body=encode(display),
    )
    changes.append(dict(type="group", id=gid, revision=1, commit_seq=seq))
    publish(db, owner, gen, seq, changes)
    execute(db, "UPDATE ac.archive SET computed=:seq WHERE owner=:owner", owner=owner, seq=seq)
