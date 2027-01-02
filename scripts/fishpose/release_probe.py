"""Run on the dedicated host, never in a production web request. No DB writes."""

import argparse
import json
import time

from PIL import Image, ImageDraw


def synthetic():
    im = Image.new("RGB", (768, 512), "#336677")
    d = ImageDraw.Draw(im)
    d.ellipse((110, 120, 590, 400), fill="#eab561")
    d.polygon([(550, 260), (675, 145), (675, 365)], fill="#eda350")
    d.ellipse((175, 208, 204, 240), fill="#0f212a")
    return im, {"bbox": [0.13, 0.21, 0.77, 0.60]}


def probe(real=False):
    from app.fishpose import android, engine

    if real:
        from app.fishpose import identity_provider, source_adapter

        rows = source_adapter.authorized(identity_provider.account()["subject"])
        if not rows:
            raise RuntimeError("NO_APPROVED_INPUT")
        record = rows[0]
        image = source_adapter.image(record)
    else:
        image, record = synthetic()
    start = time.monotonic()
    rgba, info = android.segment(image, record)
    if rgba.size != image.size or not rgba.getchannel("A").getbbox():
        raise ValueError("EMPTY_MASK")
    work, _ = engine.work_image(rgba)
    prediction = engine.predict(work)
    if prediction["algorithm"] != "R3.1" or len(prediction["points"]) != 9:
        raise ValueError("BAD_POSE")
    if real and record not in source_adapter.authorized(identity_provider.account()["subject"]):
        raise RuntimeError("ACCESS_CHANGED")
    return dict(input="approved" if real else "synthetic", segmentation=info["origin"],
                pose=prediction["algorithm"], slots=len(prediction["points"]),
                elapsed_ms=round((time.monotonic() - start) * 1000))


def run_probe(real):
    try:
        print(json.dumps(probe(real)))
    except Exception as exc:
        reason = str(exc) if str(exc) in (
            "NO_APPROVED_INPUT", "BLOCKED_ASSET", "ACCESS_CHANGED", "SEG_ERROR",
            "EMPTY_MASK", "BAD_POSE", "POSE_ERROR",
        ) else type(exc).__name__
        raise SystemExit("PROBE_BLOCKED " + reason) from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approved", action="store_true")
    args = parser.parse_args()
    run_probe(args.approved)
