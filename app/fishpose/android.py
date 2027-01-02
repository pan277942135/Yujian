"""Offline Android-policy diagnostics. Browser results never imply Android parity."""

import base64
import hashlib
import math
import time

import numpy as np
from PIL import Image

from . import android_contour, android_worker
from . import engine_magic as magic
from .geometry import SLOTS, geometry

F = np.float32


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def input_size(size):
    scale = min(F(1), F(768) / F(max(size)))
    return tuple(max(1, math.floor(float(F(d) * scale) + 0.5)) for d in size)


def _xyxy(box):
    x, y, w, h = box
    return (x, y, x + w, y + h)


def prompt(record, size):
    box = record["bbox"]
    boxes = record.get("boxes", [box])
    sel = record.get("sel", 0)
    args = magic.prompt(boxes, sel)
    if list(boxes[sel]) != list(box):
        raise ValueError("VERIFY_INSTANCE")
    raw = record.get("detector_xyxy", _xyxy(box))
    if len(raw) != 4 or not np.allclose(raw, _xyxy(box), rtol=0, atol=1e-7):
        raise ValueError("VERIFY_INSTANCE")
    x, y, r, b = map(F, raw)
    if not (0 <= x < r <= 1 and 0 <= y < b <= 1):
        raise ValueError("MAGICTOUCH_PROMPT_DETECTOR_BOX_INVALID")
    score = record.get("detector_confidence")
    if score is not None and (
        type(score) not in (float, int)
        or not math.isfinite(score)
        or F(score) < F(0.45)
        or score > 1
    ):
        raise ValueError("MAGICTOUCH_PROMPT_DETECTOR_CONFIDENCE_LOW")
    w, h = r - x, b - y
    if min(int(w * F(size[0])), int(h * F(size[1]))) < 35:
        raise ValueError("MAGICTOUCH_PROMPT_DETECTOR_BOX_TOO_SMALL")
    args["strokes"][0]["point"] = [
        {
            "x": float(x + w * t if w >= h else (x + r) / F(2)),
            "y": float((y + b) / F(2) if w >= h else y + h * t),
        }
        for t in map(F, (0.32, 0.50, 0.68))
    ]
    return args, raw


def _pixels(box, size):
    w, h = size
    l, t, r, b = (float(F(v) * F(d)) for v, d in zip(box, (w, h, w, h)))
    x = min(w - 1, max(0, math.floor(l)))
    y = min(h - 1, max(0, math.floor(t)))
    return [x, y, max(x + 1, min(w, math.ceil(r))), max(y + 1, min(h, math.ceil(b)))]


def _largest(a):
    # Padded row-major scan. Strict > keeps the first component on ties.
    h, w = a.shape
    stride = w + 2
    seen = bytearray(np.pad(a, 1).tobytes())
    best = []
    start = seen.find(b"\x01")
    while start != -1:
        q = [start]
        seen[start] = 0
        for i in q:
            for j in (i - 1, i + 1, i - stride, i + stride):
                if seen[j]:
                    seen[j] = 0
                    q.append(j)
        if len(q) > len(best):
            best = q
        start = seen.find(b"\x01", start + 1)
    result = np.zeros((h + 2, w + 2), np.uint8)
    result.flat[best] = 255
    return result[1:-1, 1:-1].copy()


class Rejected(ValueError):
    def __init__(self, code, info):
        super().__init__(code)
        self.evidence = {**info, "error": code, "safe": False}


def adapt_float(raw, grid, size, record, *, channels=1, endian="little"):
    args, box = prompt(record, size)
    w, h = grid
    if type(w) != int or type(h) != int or min(grid) < 2 or w * h > 4194304:
        raise ValueError("MAGICTOUCH_MASK_DIMENSIONS_INVALID")
    p = np.frombuffer(raw, dtype="<f4") if len(raw) == w * h * 4 else None
    if (
        channels != 1
        or endian != "little"
        or p is None
        or not np.isfinite(p).all()
        or p.min() < 0
        or p.max() > 1
    ):
        raise ValueError("MAGICTOUCH_MASK_FLOAT32_VALIDATION_FAILED")
    mask = _largest(p.reshape(h, w) >= 0.5)
    count = int(np.count_nonzero(mask))
    score = record.get("detector_confidence")
    info = dict(
        **args,
        detectorConfidence=score,
        boxSource="confirmed_box" if score is None else "detector",
        xyxy=list(box),
        grid=list(grid),
        float32LESha256=_sha(raw),
        foregroundPixels=count,
        canonicalMaskContentSha256=_sha(mask.tobytes()),
        safe=False,
    )
    if not count:
        raise Rejected("MAGICTOUCH_MASK_EMPTY_AFTER_THRESHOLD", info)
    pts, reason = android_contour.trace(mask)
    l, t, r, b = _pixels(box, grid)
    photo = _pixels(box, size)
    dw, dh = photo[2] - photo[0], photo[3] - photo[1]
    x, y, right, bottom = Image.fromarray(mask).getbbox()
    coverage = F(count) / F((r - l) * (b - t))
    span = (
        F(bottom - y) / F(b - t) if F(dh) > F(dw) * F(1.1) else F(right - x) / F(r - l)
    )
    overlaps = []
    for other in record.get("boxes", [record["bbox"]]):
        ox, oy, ex, ey = _pixels(_xyxy(other), grid)
        overlaps.append(int(np.count_nonzero(mask[oy:ey, ox:ex])))
    risks = []
    if overlaps[args["sel"]] < count * 0.9:
        risks.append("VERIFY_INSTANCE")
    if any(n and i != args["sel"] for i, n in enumerate(overlaps)) or record.get(
        "multi"
    ):
        risks.append("MULTIPLE")
    if min(x, y, w - right, h - bottom) == 0 or record.get("edge"):
        risks.append("EDGE")
    info.update(
        terminationReason=reason,
        rawPointCount=len(pts),
        coverage=float(coverage),
        majorSpan=float(span),
        photoDetection=photo,
        detectorBoxMaskPixels=[l, t, r, b],
        overlaps=overlaps,
        risks=risks,
    )
    if reason != "RETURNED_TO_START":
        raise Rejected("MAGICTOUCH_MASK_CONTOUR_OPEN", info)
    if not (
        min(dw, dh) >= 35
        and count >= 60
        and F(0.18) <= coverage <= F(0.85)
        and span >= F(0.48)
        and len(pts) >= 20
    ):
        raise Rejected("MAGICTOUCH_MASK_QUALITY_GATE_FAILED", info)
    contour = android_contour.trusted(pts, w, h)
    if not contour:
        raise Rejected("MAGICTOUCH_TRUSTED_CONTOUR_INVALID", info)
    info.update(
        **contour,
        geometryPassed=True,
        quality="GOOD" if score is not None else "UNSCORED",
        safe=score is not None and not risks,
    )
    return Image.fromarray(mask), info


def segment(image, record):
    if image.getexif().get(274, 1) != 1:
        raise ValueError("BAD_FRAME")
    start = time.monotonic()
    args, _ = prompt(record, image.size)
    if not magic._LIMIT.acquire(blocking=False):
        raise RuntimeError("SEG_BUSY")
    try:
        assets, digest = magic._assets()
        rgb = image.convert("RGB")
        work = rgb.resize(input_size(image.size), Image.Resampling.BILINEAR)
        try:
            result = android_worker._run(work, args, assets)
        except RuntimeError:
            raise
        except Exception as err:
            raise RuntimeError("SEG_ERROR") from err
        mask, info = adapt_float(
            base64.b64decode(result.pop("f32"), validate=True),
            (result.pop("width"), result.pop("height")),
            image.size,
            record,
        )
        rgba = rgb.convert("RGBA")
        rgba.putalpha(mask.resize(image.size, Image.Resampling.NEAREST))
        info.update(result)
        info.update(
            origin="MagicTouch V2 INT8",
            runtime=magic._KEY,
            manifestSha256=digest,
            modelSha256=magic._SHA,
            workerSha256=_sha(android_worker._WORKER.read_bytes()),
            parity="BLOCKED_ANDROID",
            upright=list(image.size),
            input=list(work.size),
            uprightRgbSha256=_sha(rgb.tobytes()),
            inputRgbSha256=_sha(work.tobytes()),
            rgbaSha256=_sha(rgba.tobytes()),
            resize="PIL_BILINEAR",
            restore="NEAREST",
            coldMs=(time.monotonic() - start) * 1000,
        )
        return rgba, info
    finally:
        magic._LIMIT.release()


def structure(item, evidence=None):
    """Keep the rule decision independent of edits and never infer invisible surfaces."""
    w, h = item["width"], item["height"]
    pred = (item.get("prediction") or {}) if not item.get("blind") else {}
    empty = [None] * 9
    raw = pred.get("points", empty)
    origins = pred.get("origins", empty)
    human = (
        item.get("points", empty)
        if item.get("revision") and not item.get("stale")
        else empty
    )
    points = []
    for p, origin, edit in zip(raw, origins, human):
        if edit is not None:
            points.append(
                dict(edit, origin="human" if edit.get("reviewed") else "draft")
            )
        elif p:
            points.append(dict(p, origin=origin, reviewed=False))
        else:
            points.append(None)
    box = item["bbox"]
    side = max(w * box[2], h * box[3])

    def vectors(ps):
        if not all(p and p["v"] == 2 for p in ps[:2]):
            return None, None
        x = (ps[0]["x"] - ps[1]["x"]) * w
        y = (ps[0]["y"] - ps[1]["y"]) * h
        length = math.hypot(x, y)
        if not length or length < 0.34 * side:
            return None, None
        x, y = x / length, y / length
        d = geometry(ps, w, h, side).get("d")
        return [x, y], [-d * y, d * x] if d else None

    head, dorsal = vectors(raw)
    route = pred.get("route", "REVIEW")
    risks = list(pred.get("risks", []))
    if item.get("edge"):
        risks.append("EDGE")
    if item.get("multi"):
        risks.append("MULTIPLE")
    if evidence:
        risks.extend(evidence.get("risks", []))
    if route == "REVIEW" or not head:
        route, head, dorsal = "REVIEW", None, None
    elif route != "TURN" or not dorsal or pred.get("turn") is None:
        route, dorsal = "HEAD_ONLY", None
    if route == "TURN" and risks:
        route = "REVIEW"
    turn = pred.get("turn") if route == "TURN" else None
    axis, normal = vectors(points)
    if not all(p and p.get("reviewed") for p in points[:3]):
        if head is None:
            axis = None
        if dorsal is None:
            normal = None
    anchors = {
        SLOTS[i]: points[i] if points[i] and points[i]["v"] == 2 else None
        for i in (3, 4, 5, 6, 7)
    }
    frame = {
        "name": "upright_normalized_xy",
        "width": w,
        "height": h,
        "y": "down",
        "rotation": "clockwise_deg",
        "to_pixels": [w, h],
        "from_pixels": [1 / w, 1 / h],
        "work": pred.get("workSize"),
    }
    return {
        "schema": "fishpose.structure.v1",
        "frame": frame,
        "instance": item["id"],
        "instance_version": item["instance_version"],
        "mask_version": item["mask_version"],
        "points": points,
        "r31": {
            "route": pred.get("route"),
            "turn_deg": pred.get("turn"),
            "reason": pred.get("why"),
            "version": pred.get("build"),
            "evidence": pred.get("versions", {}).get("r31"),
            "points": raw,
            "elapsed_ms": item.get("elapsed_ms"),
        },
        "k1": {
            "state": "NOT_TRAINED",
            "version": None,
            "prediction": None,
            "confidence": None,
            "points": None,
        },
        "decision": {
            "source": "r31" if pred else None,
            "head_unit_xy": head,
            "dorsal_unit_xy": dorsal,
            "route": route,
            "turn_deg": turn,
            "risks": sorted(set(risks)),
            "mirror": False,
        },
        "fishbody": {
            "snout_slot": 1,
            "tail_slot": 2,
            "pivot_slot": 7,
            "axis_source": "derived_from_points",
            "axis_valid": axis is not None,
            "axis_xy": axis,
            "normal_valid": normal is not None,
            "dorsal_xy": normal,
            "anchors": anchors,
            "centerline": None,
            "sections": None,
            "depth": None,
            "hidden_surface": None,
            "motion": "axis_only" if pred and turn is None else None,
        },
        "human_revision": item.get("revision") or None,
        "trainable": False,
    }
