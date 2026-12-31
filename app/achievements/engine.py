"""AC-V1.0-R2.2. Deterministic narrow-fact replay. No database, clock or I/O in evaluation."""

import json
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from pathlib import Path

CONFIG = json.loads(Path(__file__).with_name("v1.json").read_text())
VERSION = CONFIG["version"]
RULES = CONFIG["rules"]
SPECIES = CONFIG["species"]
THEMES = CONFIG["themes"]
LIMITS = CONFIG["thresholds"]


def exact(value, unit):
    """Canonical decimal text. Weight is stored in grams."""
    if value is None:
        return None
    scale = {"cm": 1, "kg": 1000, "jin": 500, "g": 1}[unit]
    try:
        raw = Decimal(str(value))
        limit = 1000 if unit == "cm" else 1_000_000
        if not raw.is_finite() or not 0 < raw <= limit / Decimal(scale) or raw.as_tuple().exponent < -9:
            raise ValueError
        converted = raw * scale
        if converted.quantize(Decimal(".000001")) != converted or converted <= 0:
            raise ValueError
        return format(converted.normalize(), "f")
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"invalid {unit} precision or range") from exc


def ordered(codes, card=False):
    allowed = {c for c in codes if c in RULES and (RULES[c][1] if card else RULES[c][0] != "L0")}
    if {"B03", "B04"} <= allowed:
        allowed.difference_update(("B03", "B04"))
        allowed.add("B03+B04")
    first = [c for c in CONFIG["priority"] if c in allowed]
    return first + sorted(allowed - set(first), key=lambda c: (-int(RULES[c][0][1]), c))


def group_by(rows, field):
    groups = defaultdict(list)
    for row in rows:
        if row.get(field) is not None:
            groups[row[field]].append(row)
    return groups


def _time_blocks(rows):
    """Disjoint intervals within a local day. Overlap or offset ambiguity precludes ordering."""
    if len(rows) == 1:
        return [rows]
    offsets = {r.get("offset_min") for r in rows}
    if len(offsets) > 1 or None in offsets or not all(r.get("local_time") for r in rows):
        return [rows]
    groups = []
    end = -1
    for row in sorted(rows, key=lambda r: r["local_time"]):
        t = row["local_time"]
        start = int(t[:2]) * 3600 + int(t[3:5]) * 60 + (int(t[6:]) if len(t) > 5 else 0)
        if start >= end:
            groups.append([])
        groups[-1].append(row)
        end = max(end, start + (60 if len(t) == 5 else 1))
    return groups


def _records(rows, field):
    measured = [r for r in rows if r.get(field) is not None]
    if any(not r.get("local_day") for r in measured):
        return
    best = None
    for _, day in sorted(group_by(measured, "local_day").items()):
        for block in _time_blocks(day):
            current = max(block, key=lambda r: Decimal(r[field]))
            if best is None or Decimal(current[field]) > Decimal(best[field]):
                if best and len(block) == 1:
                    yield current, best
                best = current


def _anniversary(anchor, n):
    try:
        return anchor.replace(year=anchor.year + n)
    except ValueError:
        return date(anchor.year + n, 2, 28)


# Families are evaluated together when one consumes another's evidence.
FAMILIES = {
    "anchor": {"A01", "D05"},
    "members": {"A02", "A04", "A05", "A06", "A07", "A08", *THEMES},
    "places": {"T18", "T20", "T21", "C01", "C02", "C03", "C04", "C05", "C06", "C07"},
    "count": {"D01"},
    "seasons": {"D02", "D03", "D04"},
    "records": {
        "B01",
        "B02",
        "B03",
        "B04",
        "B05",
        "B06",
        "B07",
        "B08",
        "C08",
        "D06",
        "E05",
        "E06",
        "E07",
        "E08",
    },
    "days": {"E01", "E02", "E03"},
}
DEPENDENCIES = {
    "species": {"members", "places", "seasons", "records", "days"},
    "local_day": {"places", "seasons", "records", "days"},
    "local_time": {"places", "records"},
    "offset_min": {"records"},
    "water": {"places", "records"},
    "water_type": {"places"},
    "city": {"places"},
    "province": {"places"},
    "cm": {"records"},
    "g": {"records"},
}


def affected(before, after, delta):
    left = before if before and before["active"] else {}
    right = after if after and after["active"] else {}
    names = set()
    if bool(left) != bool(right):
        names.add("count")
    if "anchor" in delta or "opened" in delta:
        names.add("anchor")
    for key, dependencies in DEPENDENCIES.items():
        if left.get(key) != right.get(key):
            names.update(dependencies)
    return names


def evaluate(epoch, facts, *, anchor=None, opened=None, proofs=None, families=None):
    """Derive all active events as of a committed prefix. facts are indexed by unique ID.

    Only the consumer can provide first-save, journal-open and historical operation proofs.
    Event identity is independent of generation, rule/art revision and trigger replacement.
    """
    wanted = set(FAMILIES) if families is None else families
    rows = sorted((r for r in facts.values() if r["active"]), key=lambda r: r["seq"])
    species = group_by(rows, "species")
    if not species.keys() <= set(SPECIES):
        raise ValueError("unreleased species")
    days = group_by(rows, "local_day")
    waters = group_by(rows, "water")
    cities = group_by(rows, "city")
    events = {}

    def emit(code, refs, scope=None, occurrence="once", *, trigger=None, work=None, tier=None, **details):
        scope = scope if scope is not None else code
        family = "NEW_SPECIES_DAY" if code in ("E01", "E02") else code
        identity = json.dumps([epoch, family, scope, occurrence], separators=(",", ":"))
        key = sha256(identity.encode()).hexdigest()
        variant = (
            scope
            if code == "A02"
            else refs[0]["species"]
            if code == "E05"
            else str(tier)
            if code == "D01"
            else None
        )
        asset = "yj_badge_" + code.lower() + ("_" + variant if variant else "")
        slot = ("A02/" + scope if code == "A02" else code) if RULES[code][2] else None
        if trigger is None and refs:
            trigger = max(refs, key=lambda r: r["seq"])
        catch_id = trigger["id"] if trigger and trigger.get("origin") != "HISTORY" else None
        event = dict(
            event_id=key,
            family=family,
            code=code,
            scope=scope,
            occurrence=occurrence,
            catch_id=catch_id,
            asset_key=asset,
            slot=slot,
            variant=variant,
            work=work,
            tier=tier,
            details=details,
            refs=[r["id"] for r in refs],
        )
        events[key] = event
        return event

    if anchor and "anchor" in wanted:
        emit("A01", [], scope="first-save", saved_day=anchor)
        if opened:
            for n in LIMITS["D05"]:
                due = _anniversary(date.fromisoformat(anchor), n)
                if due.isoformat() <= opened:
                    emit("D05", [], n, tier=n, due=due.isoformat())

    if "members" in wanted:
        members = [v[0] for v in species.values()]
        for sp, group in species.items():
            emit("A02", [group[0]], sp)
        for code, n in zip(("A04", "A05", "A06", "A07", "A08"), (3, 5, 10, 15, 20)):
            if len(members) >= n:
                emit(code, members[:n], n, work="growth/" + code if n in (5, 10, 20) else None)
        for code, spec in THEMES.items():
            selected = [r for r in members if r["species"] in spec["members"]]
            n = spec["min_distinct"]
            if len(selected) >= n:
                emit(code, selected, trigger=selected[n - 1], work="theme/" + code)

    if "places" in wanted:
        for code, required, condition in (
            (
                "T18",
                ("silver_carp", "bighead_carp", "topmouth_culter"),
                lambda r: r.get("water_type") in ("LAKE", "RESERVOIR"),
            ),
            (
                "T20",
                ("yellow_catfish", "chinese_catfish"),
                lambda r: (
                    r.get("local_day")
                    and r.get("local_time")
                    and (r["local_time"] < "05:00" or r["local_time"] >= "20:00")
                ),
            ),
        ):
            selected = [next((r for r in species.get(sp, []) if condition(r)), None) for sp in required]
            if all(selected):
                emit(code, selected)
        for code, groups, n in (("T21", cities, 3), ("C07", waters, 5)):
            for place, group in groups.items():
                selected = [v[0] for v in group_by(group, "species").values()]
                if len(selected) >= n:
                    emit(
                        code,
                        selected,
                        place,
                        trigger=selected[n - 1],
                        work="water/" + place if code == "C07" else None,
                    )
        for water, group in waters.items():
            emit("C01", [group[0]], water)
        for sp, group in species.items():
            places = group_by(group, "water")
            if len(places) >= 3:
                emit("C06", [v[0] for v in places.values()][:3], sp)
        for code, groups in (
            ("C02", waters),
            ("C03", waters),
            ("C04", cities),
            ("C05", group_by(rows, "province")),
        ):
            for n in {"C02": [3], "C03": [5]}.get(code, LIMITS.get(code)):
                if len(groups) >= n:
                    emit(code, [v[0] for v in groups.values()][:n], n, tier=n)
    if "count" in wanted:
        for n in LIMITS["D01"]:
            if len(rows) >= n:
                emit("D01", rows[:n], n, tier=n)
    if "seasons" in wanted:
        for n in LIMITS["D02"]:
            if len(days) >= n:
                emit("D02", [v[0] for v in days.values()][:n], n, tier=n)
        for sp, group in [(None, rows), *species.items()]:
            seasons = {}
            for r in group:
                if r.get("local_day"):
                    seasons.setdefault(int(r["local_day"][5:7]) % 12 // 3, r)
            if len(seasons) == 4:
                emit(
                    "D04" if sp else "D03", list(seasons.values()), sp, work=None if sp else "seasons/D03"
                )

    if "records" in wanted:
        records = defaultdict(dict)
        for field, same, overall, annual, milestone in (
            ("cm", "B01", "B03", "B07", "B05"),
            ("g", "B02", "B04", "B08", "B06"),
        ):
            for n in LIMITS[milestone + "_" + field]:
                reached = next((r for r in rows if r.get(field) and Decimal(r[field]) >= n), None)
                if reached:
                    emit(milestone, [reached], n, tier=n, value=reached[field])
            for sp, group in [(None, rows), *species.items()]:
                for curr, old in _records(group, field):
                    code = same if sp else overall
                    records[curr["id"]][code] = old
                    emit(
                        code,
                        [curr, old],
                        sp,
                        curr["id"],
                        trigger=curr,
                        previous=old[field],
                        value=curr[field],
                    )
                if sp and not any(r.get(field) and not r.get("local_day") for r in group):
                    years = defaultdict(list)
                    for r in group:
                        if r.get("local_day"):
                            years[r["local_day"][:4]].append(r)
                    for year, subset in years.items():
                        for curr, old in _records(subset, field):
                            emit(
                                annual,
                                [curr, old],
                                [year, sp],
                                curr["id"],
                                trigger=curr,
                                previous=old[field],
                                value=curr[field],
                            )

        returns = {}
        for code, groups in (("C08", waters), ("D06", species)):
            for place, group in groups.items():
                if any(not r.get("local_day") for r in group):
                    continue
                previous = None
                prior = []
                last_card = None
                for day, items in sorted(group_by(group, "local_day").items()):
                    today = date.fromisoformat(day)
                    if previous and (today - previous).days >= LIMITS[code + "_days"]:
                        block = _time_blocks(items)[0]
                        first = block[0]
                        limited = last_card is not None and (today - last_card).days < 365
                        if not limited and len(block) == 1:
                            last_card = today
                        old = prior[0]
                        event = emit(
                            code,
                            [old, first],
                            place,
                            [previous.isoformat(), day],
                            trigger=first,
                            limited=limited or len(block) > 1,
                        )
                        if len(block) > 1:
                            event["catch_id"] = None
                        elif code == "D06":
                            returns[first["id"]] = (old, limited)
                    previous, prior = today, items

    if "days" in wanted:
        new_days = defaultdict(list)
        for group in species.values():
            if all(r.get("local_day") for r in group):
                first = min(group, key=lambda r: r["local_day"])
                new_days[first["local_day"]].append(first)
        for day, group in new_days.items():
            if len(group) >= 2:
                selected = sorted(group, key=lambda r: r["seq"])
                emit(
                    "E01" if len(group) == 2 else "E02",
                    selected,
                    day,
                    trigger=selected[min(2, len(group) - 1)],
                    count=len(group),
                )
        for day, group in days.items():
            selected = [v[0] for v in group_by(group, "species").values()]
            if len(selected) >= 5:
                emit("E03", selected, day, trigger=selected[4], work="day/" + day)
    if "records" in wanted:
        for cid, broken in records.items():
            r = facts[cid]
            if {"B01", "B02"} <= broken.keys():
                emit("E05", [r, broken["B01"], broken["B02"]], occurrence=cid, trigger=r)
            old_records = [broken[c] for c in ("B01", "B02") if c in broken]
            if cid in returns and old_records:
                old, limited = returns[cid]
                emit("E07", [r, old, *old_records], r["species"], cid, trigger=r, limited=limited)
        for cid, proof in (proofs or {}).items():
            r = facts[cid]
            if not r["active"] or r.get("species") != proof["species"]:
                continue
            old = [records[cid][code] for code in proof["records"] if code in records[cid]]
            if old:
                emit("E06", [r, *old], r["species"], trigger=r)
            valid = {
                code: ids
                for code, ids in proof["themes"].items()
                if all(facts[k]["active"] and facts[k].get("species") == sp for k, sp in ids.items())
            }
            if len(valid) >= 2:
                emit(
                    "E08",
                    [facts[k] for k in sorted(set().union(*valid.values()))],
                    occurrence=cid,
                    trigger=r,
                    themes=sorted(valid),
                )
    return events


def operation_proof(row, events, ever, facts):
    """Capture first-ever differences once, before updating the historical key set."""
    if row.get("origin") != "LIVE" or not row.get("species"):
        return None
    delta = [v for k, v in events.items() if k not in ever and v["catch_id"] == row["id"]]
    codes = {v["code"] for v in delta}
    records = sorted(codes & {"B03", "B04"}) if "A02" in codes else []
    themes = {
        v["code"]: {k: facts[k]["species"] for k in v["refs"]} for v in delta if v["code"] in THEMES
    }
    if records or len(themes) >= 2:
        return dict(species=row["species"], records=records, themes=themes, version=VERSION)
    return None
