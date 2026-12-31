"""Executable synthetic examples and boundary checks against the frozen AC pack."""

import json
from datetime import date, timedelta
from pathlib import Path
from zipfile import ZipFile

import pytest

from app.achievements.engine import (
    CONFIG,
    RULES,
    SPECIES,
    THEMES,
    evaluate,
    exact,
    operation_proof,
    ordered,
)


def fixture(name):
    path = Path(__file__).resolve().parents[1] / "docs/achievements/AC_DEV_01_02/AC_V1.zip"
    with ZipFile(path) as f:
        return json.loads(f.read(name + ".json"))


def fact(i, sp=None, day=None, **kw):
    d = (date(2024, 1, 1) + timedelta(days=day)).isoformat() if isinstance(day, int) else day
    return dict(id=str(i), seq=i, species=sp, local_day=d, active=True, origin="LIVE") | kw


def run(*rows, anchor=None, opened=None):
    facts = {r["id"]: r for r in rows}
    return list(evaluate("e", facts, anchor=anchor, opened=opened).values())


def by_code(*rows):
    return {r["code"]: r for r in run(*rows)}


def check_delta(rows, expected):
    before = by_code(*rows[:-1])
    now = by_code(*rows)
    assert set(now) - set(before) >= set(expected)


def live(rows):
    facts, ever, proofs = {}, set(), {}
    for row in rows:
        facts[row["id"]] = row
        events = evaluate("e", facts, proofs=proofs)
        proof = operation_proof(row, events, ever, facts)
        if proof:
            proofs[row["id"]] = proof
            events = evaluate("e", facts, proofs=proofs)
        delta = [v for k, v in events.items() if k not in ever]
        ever.update(events)
    return delta, proofs


def test_release_projection_and_nine_selections():
    contract = fixture("spec/contract")
    assert CONFIG == dict(
        version=contract["version"],
        species=list(contract["species"]),
        themes=contract["themes"],
        thresholds=contract["thresholds"],
        rules={k: [v["fx"], v["card"], v["wear"]] for k, v in contract["rules"].items()},
        priority=fixture("spec/motion")["priority"],
    )
    assets = fixture("spec/badge_asset_manifest")["assets"]
    for code, (_, card, wear) in RULES.items():
        keys = (
            SPECIES
            if code in ("A02", "E05")
            else CONFIG["thresholds"]["D01"]
            if code == "D01"
            else [None]
        )
        for k in keys:
            art = assets["yj_badge_" + code.lower() + ("_" + str(k) if k else "")]
            assert (art["rule_code"], art["card_allowed"], art["wear_allowed"]) == (code, card, wear)
    for codes, primary, card in fixture("spec/entry")["cases"]:
        assert [(ordered(codes.split(), flag) or [None])[0] for flag in (False, True)] == [primary, card]


def test_Q01_Q02_Q03_Q08_Q22_Q23_Q26():
    assert not run(fact(1))
    assert [e["code"] for e in run(fact(1), anchor="2024-02-29")] == ["A01"]
    fish = [
        fact(i, sp, i)
        for i, sp in enumerate([s for s in SPECIES if s != "yellowfin_culter"] + ["yellowfin_culter"])
    ]
    assert set(by_code(*fish[:1])) == {"A02"}
    for code, n in zip(["A04", "A05", "A06", "A07", "A08"], [3, 5, 10, 15, 20]):
        check_delta(fish[:n], [code])
    assert not set(by_code(*fish)) & {"T10", "T11", "T12", "T13", "E04", "B09"}
    assert set(by_code(*fish[:3])) == {"A02", "A04"}
    for opened, n in [
        (None, 0),
        ("2025-02-27", 0),
        ("2025-02-28", 1),
        ("2027-02-28", 2),
        ("2029-02-28", 3),
    ]:
        assert (
            sum(
                v["code"] == "D05"
                for v in run(fact(1, day="2019-01-01"), anchor="2024-02-29", opened=opened)
            )
            == n
        )
    rows = [fact(i, origin="HISTORY") for i in range(105)]
    assert [(e["tier"], e["catch_id"]) for e in run(*rows)] == [(10, None), (50, None), (100, None)]


@pytest.mark.parametrize("code", THEMES)
def test_themes_Q06(code):
    members = THEMES[code]["members"]
    n = THEMES[code]["min_distinct"]
    rows = [fact(i, sp, i) for i, sp in enumerate(members)]
    check_delta(rows[:n], [code])
    assert code not in by_code(*rows[: n - 1], fact(8, members[0]))
    assert len(by_code(*rows)[code]["refs"]) == len(members)
    if code == "T07":
        assert {v["code"] for v in live([fact(-1, "mud_carp", -1), *rows])[0]} == {"A02"}


@pytest.mark.parametrize("tx", ["TX3", "TX4"])
def test_Q04_Q05_Q07(tx):
    spec = next(t for t in fixture("fixtures/traces") if t["id"] == tx)
    rows = [fact(i, sp, i) for i, sp in enumerate(spec["species"])]
    delta, proofs = live(rows)
    codes = {e["code"] for e in delta}
    assert codes == set(spec["last"]["codes"])
    assert ordered(codes)[0] == ordered(codes, True)[0] == spec["last"]["primary"]
    if tx == "TX3":
        assert sorted(e["work"] for e in delta if e["work"]) == sorted(spec["last"]["works"])
    else:
        assert not live([r | {"origin": "IMPORT"} for r in rows])[1]
        facts = {v["id"]: v for v in rows}
        facts["0"]["active"] = False
        assert "E08" not in {v["code"] for v in evaluate("e", facts, proofs=proofs).values()}


@pytest.mark.parametrize(
    "unit,val,result",
    [
        ("kg", "0.499999999", "499.999999"),
        ("jin", "1", "500"),
        ("cm", "49.999999", "49.999999"),
        ("cm", "1000", "1000"),
    ],
)
def test_decimal(unit, val, result):
    assert exact(val, unit) == result


@pytest.mark.parametrize("val", ["NaN", "Infinity", 0, True, "1000.000001", "49.9999999", "1e-1000"])
def test_bad_decimal(val):
    with pytest.raises(ValueError):
        exact(val, "cm")


def test_Q09_Q10_Q11_Q12_Q13_TX9():
    sp = "grass_carp"
    old = fact(1, sp, 0, cm="49.999999", g="499.999999")
    new = fact(2, sp, 0, cm="50", g="500")
    assert set(by_code(old, new)) == {"A02", "B05", "B06"}
    assert [(e["code"], e["tier"]) for e in run(fact(1, sp, 0, cm="100", g="2500")) if e["tier"]] == [
        ("B05", 50),
        ("B05", 80),
        ("B05", 100),
        ("B06", 500),
        ("B06", 2500),
    ]
    for r in [old | {"local_day": None}, new | {"id": "3", "local_day": "2023-12-31"}]:
        assert not set(by_code(r, new)) & {"B01", "B02", "B03", "B04", "B07", "B08", "E05"}
    old = fact(1, sp, 0, cm="42", g="900")
    new = fact(2, sp, 1, cm="42", g="920")
    assert set(by_code(fact(0, None, -1, cm="48", g="999"), old, new)) == {"A02", "B02", "B06", "B08"}
    double = fact(3, sp, 2, cm="42.6", g="1280")
    events = by_code(old, new, double)
    assert events["E05"]["refs"] == ["3", "1", "2"]
    assert events["E05"]["variant"] == sp
    assert {"B01", "B02", "B03", "B04", "B07", "B08"} <= events.keys()
    assert set(by_code(old | {"species": None}, double)) & {
        "B01",
        "B02",
        "B03",
        "B04",
        "B07",
        "B08",
        "E05",
    } == {"B03", "B04"}
    assert set(by_code(old | {"local_day": "2023-12-31"}, double)) & {"B07", "B08"} == set()
    rows = [
        old | {"offset_min": 480, "local_time": "10:00:00"},
        double | {"local_day": old["local_day"], "offset_min": 480, "local_time": "10:00:00"},
    ]
    assert "B03" not in by_code(*rows)
    assert "B03" in by_code(rows[0], rows[1] | {"local_time": "10:00:01"})
    assert "B03" not in by_code(rows[0] | {"local_time": "10:00"}, rows[1] | {"local_time": "10:00:01"})


def test_Q14():
    first = fact(1, "grass_carp", 0, cm="42")
    second = fact(2, "mandarin_fish", 1, cm="43")
    assert {e["code"] for e in live([first, second])[0]} == {"A02", "B03", "E06"}
    assert not live([first, second | {"origin": "BACKFILL"}])[1]
    assert not live([first, second | {"cm": "42"}])[1]


def test_Q15_Q16_Q17_Q24():
    sp = "grass_carp"
    water = fact(1, None, 0, water="w")
    old = fact(2, sp, 178, g="900")
    new = fact(3, sp, 386, g="999", water="w")
    events = by_code(water, old, new)
    assert {"C08", "D06", "B02", "E07"} <= events.keys()
    assert "E07" not in by_code(water, old, new, fact(4, sp, 386))
    assert (
        not {"D06", "C08"}
        & by_code(water, old | {"local_day": "2024-07-04"}, fact(5, sp, 364, water="w")).keys()
    )
    assert {"C08", "D06"} <= by_code(water, fact(2, sp, 185), fact(3, sp, 365, water="w")).keys()
    assert "C08" not in by_code(water, old, new, fact(4, day=100, water="w"))
    assert "D06" not in by_code(old, new, fact(4, sp))
    assert [
        v["details"]["limited"]
        for v in run(*[fact(i, sp, d) for i, d in enumerate([0, 180, 360, 540, 720])])
        if v["code"] == "D06"
    ] == [False, True, True, False]


def test_Q18_Q19_Q20_Q21():
    rows = [fact(i, sp, 0, city="c") for i, sp in enumerate(SPECIES[:5])]
    e1 = by_code(*rows[:2])["E01"]
    e2 = by_code(*rows[:3])["E02"]
    assert e1["event_id"] == e2["event_id"] == by_code(*rows[:4])["E02"]["event_id"]
    assert "E01" not in by_code(*rows)
    assert "E03" not in by_code(*rows[:4])
    assert "E03" in by_code(*rows, *[fact(i + 5, sp, -i - 1) for i, sp in enumerate(SPECIES[:5])])
    check_delta(rows[:3], ["T21"])
    assert not {"C04", "C01"} & by_code(*rows).keys()
    a = fact(1, "yellow_catfish", 0, local_time="20:00")
    b = fact(2, "chinese_catfish", 1, local_time="05:00")
    assert "T20" not in by_code(a, b)
    assert "T20" in by_code(a, b | {"local_time": "04:59"})
    assert "T20" not in by_code(a | {"local_time": None}, b | {"local_time": "04:59"})
    rows = [
        fact(i, sp, water_type="LAKE")
        for i, sp in enumerate(["silver_carp", "bighead_carp", "topmouth_culter"])
    ]
    assert "T18" in by_code(*rows)
    assert "T18" not in by_code(*rows[:-1], rows[-1] | {"water_type": "RIVER"})


def test_place_time_and_count_thresholds():
    rows = [fact(i, "grass_carp", i, water=str(i), city=str(i), province=str(i)) for i in range(10)]
    check_delta(rows[:1], ["C01"])
    check_delta(rows[:2], ["C05"])
    check_delta(rows[:3], ["C02", "C04", "C06"])
    check_delta(rows[:5], ["C03"])
    check_delta(rows, ["D01", "D02"])
    check_delta([fact(i, sp, water="w") for i, sp in enumerate(SPECIES[:5])], ["C07"])
    check_delta([fact(i, "grass_carp", d) for i, d in enumerate([0, 90, 180, 270])], ["D03", "D04"])
    assert "D04" not in by_code(*[fact(i, None, d) for i, d in enumerate([0, 90, 180, 270])])
    for code in ("C04", "C05", "D01", "D02"):
        assert [
            e["tier"]
            for e in run(*[fact(i, None, i, city=str(i), province=str(i)) for i in range(1000)])
            if e["code"] == code
        ] == CONFIG["thresholds"][code]


def test_incremental_matches_full_replay_on_mixed_revisions():
    from random import Random
    from types import SimpleNamespace
    from app.achievements.engine import FAMILIES
    from app.achievements.worker import projection

    assert set().union(*FAMILIES.values()) == RULES.keys()
    assert sum(map(len, FAMILIES.values())) == len(RULES)
    random = Random(906)
    state, facts, proofs, ever = {}, {}, {}, set()
    for seq in range(1, 161):
        i = seq if seq <= 35 else random.randint(1, 35)
        key = str(i)
        if key not in facts:
            r = fact(
                i,
                random.choice([None, *SPECIES]),
                random.randrange(400),
                water=str(random.randrange(5)),
                city=str(random.randrange(3)),
                province=str(i % 4),
                cm=str(i + 10),
                g=str(i * 10),
                revision=1,
            )
            kind = "CREATE"
        else:
            r = facts[key].copy()
            kind = "PATCH"
            r["revision"] += 1
            field = random.choice(
                ["species", "active", "local_day", "water", "cm", "g", "city", "water_type", "province"]
            )
            r[field] = {
                "species": random.choice([None, *SPECIES]),
                "active": not r["active"],
                "local_day": random.choice([None, "2025-10-11", "2026-01-01"]),
                "water": str(seq % 3),
                "cm": str(seq),
                "g": str(seq * 500),
                "city": str(seq % 10),
                "water_type": "LAKE",
                "province": str(seq % 8),
            }[field]
        facts[key] = r
        entry = SimpleNamespace(
            id=key, kind=kind, delta={"fact": r}, group_id="g" + str(seq), actor="test"
        )
        projection(state, entry, "epoch")
        expected = evaluate("epoch", facts, proofs=proofs)
        if kind == "CREATE":
            proof = operation_proof(r, expected, ever, facts)
            if proof:
                proofs[key] = proof
                expected = evaluate("epoch", facts, proofs=proofs)
        ever.update(expected)
        recorded = state["entities"]["event"]
        assert recorded.keys() == ever
        assert {k for k, v in recorded.items() if v["state"] == "ACTIVE"} == expected.keys(), seq
        for k, ref in expected.items():
            assert {field: recorded[k][field] for field in ref} == ref, (seq, k)
            assert recorded[k]["sources"] == [facts[cid]["revision"] for cid in ref["refs"]]
        assert {k for k, v in state["entities"]["slot"].items() if v["state"] == "ACTIVE"} == {
            v["slot"] for v in expected.values() if v["slot"]
        }


def test_first_edition_and_current_T07_Q06():
    from types import SimpleNamespace
    from app.achievements.worker import projection

    state = {}

    def step(row, kind):
        entry = SimpleNamespace(
            id=row["id"], kind=kind, delta={"fact": row}, group_id=str(row["seq"]), actor="test"
        )
        return projection(state, entry, "epoch")

    rows = [fact(i, sp, i, revision=1) for i, sp in enumerate(THEMES["T07"]["members"], 1)]
    for row in rows:
        step(row, "CREATE")
    work = state["entities"]["work"]["theme/T07"]
    assert work["first"] == ["1", "2"] and work["current"] == ["1", "2", "3"]
    step(rows[0] | {"active": False, "revision": 2}, "DELETE")
    work = state["entities"]["work"]["theme/T07"]
    assert work["first"] == ["2"] and work["current"] == ["2", "3"]


def test_new_year_midnight_and_record_beyond_page_one():
    a = fact(1, "yellow_catfish", "2024-12-31", local_time="23:59", offset_min=480, cm="85")
    b = fact(2, "chinese_catfish", "2025-01-01", local_time="00:00", offset_min=480)
    assert "T20" in by_code(a, b)
    middle = [fact(i, None, None) for i in range(3, 105)]
    c = fact(105, "yellow_catfish", "2025-01-01", local_time="00:00", offset_min=480, cm="80")
    assert not {"B01", "B03", "B07"} & by_code(a, b, *middle, c).keys()
    assert set(by_code(a, b, *middle, c | {"cm": "86"})) & {"B01", "B03", "B07"} == {"B01", "B03"}


def test_exact_reunion_limit_and_corrected_previous_record():
    rows = [fact(i, "grass_carp", day, cm=str(i * 10)) for i, day in enumerate([0, 180, 365, 545], 1)]
    for code in ("D06", "E07"):
        assert [e["details"]["limited"] for e in run(*rows) if e["code"] == code] == [False, True, False]
    first = fact(1, "grass_carp", 0, cm="40")
    third = fact(2, "grass_carp", 62, cm="50")
    second = fact(3, "grass_carp", 31, cm="55", origin="BACKFILL")
    assert by_code(first, third)["B01"]["catch_id"] == "2"
    assert [e["catch_id"] for e in run(first, third, second) if e["code"] == "B01"] == ["3"]
