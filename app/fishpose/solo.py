"""Explicit review scopes; no inference path is allowed to sign a revision."""

import os, hmac, statistics
from app.secure import _configured_key
from .geometry import require, CORE
from .storage import dump

POLICY = "solo_r31_v1"


def real():
    return os.getenv("FISHPOSE_SOURCE_MODE") == "approved_readonly"


def enabled():
    return real() or os.getenv("FISHPOSE_SOLO") == "1"


def token(item):
    payload = [POLICY] + [
        item[k]
        for k in (
            "assignment_id",
            "revision",
            "instance_version",
            "mask_version",
            "prediction_id",
        )
    ]
    return hmac.digest(
        _configured_key().encode(), dump(payload).encode(), "sha256"
    ).hex()


def decorate(item, data):
    if not enabled() or item["batch_mode"] != "review":
        return
    pred = item.get("prediction")
    done = item["status"] in (
        "six_reviewed",
        "direction_reviewed",
        "partial",
        "excluded",
    )
    ready = (item["safe"] or item.get("individual_ready", False)) and (
        not item["revision"] or data.get("action") in ("undo", "undo_last")
    )
    six = ready and all(pred["points"][i] and pred["points"][i]["v"] == 2 for i in CORE)
    state = "done" if done else "ready" if ready else "repair" if pred else "failed"
    item.update(
        solo=True,
        policy=POLICY,
        solo_status=state,
        manual_only=not pred,
        can_direction=ready,
        can_six=six,
        safe=ready and item["safe"],
        display_token=token(item),
        failure_reason="" if pred else "暂无自动预标，可重试或手动标点",
        review_basis=data.get("review_basis"),
        corrected=bool(data.get("changes")),
        elapsed_ms=data.get("elapsed_ms", 0),
        operations=data.get("operations", 0),
    )
    if not pred:
        item["failure_reason"] = {
            "BLOCKED_ASSET": "分离运行时未就绪",
            "IMAGE_UNAVAILABLE": "原图不可读",
            "QUALITY_REJECTED": "分离质量未达标",
            "POSE_UNAVAILABLE": "姿态预标失败",
        }.get(item.get("job_reason"), item["failure_reason"])
        if item.get("job_state") in ("queued", "running"):
            item.update(solo_status="preparing", failure_reason="后台正在准备")
    if not item["mask_version"]:
        item.update(mask=None, mask_thumb=None)


def validate(item, body):
    require(
        hmac.compare_digest(
            str(body.get("display_token", "")).encode(), token(item).encode()
        ),
        "请刷新后重新核对",
        409,
    )


def confirm(item, body, ps):
    validate(item, body)
    six = body["action"] == "confirm_six"
    slots = CORE if six else CORE[:3]
    require(body.get("displayed") == [i + 1 for i in slots], "必须展示确认范围内的点")
    require(all(p is None or i in slots for i, p in enumerate(ps)), "签署超出范围")
    require(not item["stale"] and item["solo_status"] != "done", "版本已更新", 409)
    pred = item["prediction"]
    require(pred is not None, "无预标，请手动标注")
    restored = list(item["points"])
    for i in slots:
        require(ps[i] and ps[i]["v"] == 2, "点不可见")
        restored[i] = dict(ps[i], reviewed=True)
    require(
        item["can_six" if six else "can_direction"],
        "不满足快捷确认条件",
    )
    return restored, "six" if six else "three"


def delta(item, ps, slots):
    original = (item["prediction"] or {}).get("points") or [None] * 9

    def coords(p):
        return [p[k] for k in ("x", "y", "v")] if p else None

    return [
        dict(slot=i + 1, before=coords(original[i]), after=coords(ps[i]))
        for i in slots
        if coords(original[i]) != coords(ps[i])
    ]


def receipt(data, item, body):
    data.update(
        policy=POLICY,
        independent_validation=False,
        review_basis="manual_only"
        if item["manual_only"]
        else "human_reviewed_assisted",
        changes=delta(
            item, data["points"], CORE[:3] if data["mode"] == "three" else range(9)
        ),
    )
    for k, limit in [("elapsed_ms", 86400000), ("operations", 100000)]:
        value = body.get(k, 0)
        require(type(value) == int and 0 <= value <= limit, "操作计数不合法")
        data[k] = value


def metrics(items, counts):
    for k in ("ready", "repair", "failed", "done"):
        counts[k] = sum(r.get("solo_status") == k for r in items)
    confirmed = [
        r
        for r in items
        if r["status"] in ("direction_reviewed", "six_reviewed", "partial")
    ]
    durations = sorted(r["elapsed_ms"] for r in confirmed if r.get("elapsed_ms"))
    counts.update(
        todo=len(items) - counts["done"],
        confirmed=len(confirmed),
        corrected=sum(r.get("corrected", False) for r in confirmed),
        operations=sum(r.get("operations", 0) for r in confirmed),
        median_ms=statistics.median(durations) if durations else None,
        p90_ms=durations[(9 * len(durations) - 1) // 10] if durations else None,
    )
    counts["unchanged"] = len(confirmed) - counts["corrected"]
