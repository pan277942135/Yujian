import math
from fastapi import HTTPException

SLOTS = (
    "snout tail_tip back eye operculum dorsal_fin peduncle pectoral_fin belly".split()
)
CORE = (0, 1, 2, 3, 6, 8)


def require(ok, detail, code=422):
    if not ok:
        raise HTTPException(code, detail)


def unit(v):
    return type(v) in (int, float) and 0 <= v <= 1


def points(raw):
    require(type(raw) == list and len(raw) == 9, "必须保留九个点位")
    result = []
    for p in raw:
        if p is None:
            result.append(None)
            continue
        require(
            isinstance(p, dict) and type(p.get("v")) == int and p["v"] in (0, 1, 2),
            "可见性错误",
        )
        reason = p.get("reason", "")
        require(
            isinstance(reason, str)
            and len(reason) <= 200
            and (p["v"] or reason.strip()),
            "缺失点需要原因",
        )
        require(unit(p.get("x")) and unit(p.get("y")), "坐标越界")
        result.append(
            dict(
                x=p["x"] if p["v"] else 0,
                y=p["y"] if p["v"] else 0,
                v=p["v"],
                reason=reason,
                reviewed=p.get("reviewed") is True,
            )
        )
    return result


def geometry(ps, w, h, long_side):
    if not all(p and p.get("v") == 2 for p in ps[:3]):
        return dict(turn=None, why="前三点需清晰可见")
    (hx, hy), (tx, ty), (bx, by) = [(p["x"] * w, p["y"] * h) for p in ps[:3]]
    x, y = hx - tx, hy - ty
    length = math.hypot(x, y)
    cross = x * (by - ty) - y * (bx - tx)
    if length < 0.34 * long_side or not length:
        return dict(turn=None, why="头尾距离过短")
    if abs(cross) < 0.026 * length**2:
        return dict(turn=None, why="背侧证据不足")
    d = 1 if cross > 0 else -1
    return dict(
        turn=math.degrees(math.atan2(y * d, -x * d)), d=d, length=length, why=""
    )


def classify(action, mode, ps, reason, w, h, side):
    require(mode in ("three", "six"), "错误模式")
    geom = geometry(ps, w, h, side)
    if action in ("hold", "excluded"):
        require(reason.strip(), "需要原因")
        return action, False, geom
    if action == "save_draft":
        return "draft", False, geom
    require(action in ("submit", "partial"), "未知操作")
    required = CORE if mode == "six" else CORE[:3]
    require(
        all(ps[i] and ps[i]["reviewed"] for i in required), "需要逐点核实或注明缺失"
    )
    if action == "partial" or any(ps[i]["v"] != 2 for i in required):
        return "partial", False, geom
    require(geom["turn"] is not None, geom["why"])
    return (
        ("six_reviewed" if mode == "six" else "direction_reviewed"),
        mode == "six",
        geom,
    )


def disagreements(a, b, w, h, side):
    ga, gb = a["geometry"], b["geometry"]
    issues = []
    length = min(ga.get("length", side), gb.get("length", side))
    for i in CORE:
        x, y = a["points"][i], b["points"][i]
        if (x or {}).get("v") != (y or {}).get("v"):
            issues.append(f"{i + 1} 可见性")
        elif (
            x
            and x["v"]
            and math.hypot((x["x"] - y["x"]) * w, (x["y"] - y["y"]) * h) > 0.03 * length
        ):
            issues.append(f"{i + 1} 偏差超过3%")
    if ga["turn"] is not None and gb["turn"] is not None:
        if abs((ga["turn"] - gb["turn"] + 180) % 360 - 180) > 5:
            issues.append("角差超过5°")
        if ga["d"] != gb["d"]:
            issues.append("方向不一致")
    if a["mode"] != b["mode"]:
        issues.append("模式不同")
    return issues
