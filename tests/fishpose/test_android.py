import base64
import hashlib
import json

import numpy as np
import pytest
from PIL import Image

from app.fishpose import android as a

BOX = {"bbox": [0, 0, 1, 1]}


def sample():
    p = np.zeros((100, 100), "<f4")
    p[30:70, 20:80] = 0.5
    return p


def adapt(p, record=BOX, **kw):
    return a.adapt_float(p.tobytes(), p.shape[::-1], (1000, 1000), record, **kw)


def test_lcc():
    p = sample()
    p[70:80, 80:90] = 1
    p[29, :] = np.nextafter(np.float32(0.5), np.float32(0))
    im, e = adapt(p)
    expected = np.uint8(sample() >= 0.5) * 255
    assert im.tobytes() == expected.tobytes()
    assert (
        e["canonicalMaskContentSha256"]
        == hashlib.sha256(expected.tobytes()).hexdigest()
    )
    assert e["terminationReason"] == "RETURNED_TO_START" and e["rawPointCount"] == 196
    assert e["segmentCount"] >= 3 and e["quality"] == "UNSCORED" and not e["safe"]
    assert e["coverage"] == pytest.approx(0.24) and e["majorSpan"] == pytest.approx(
        0.60
    )
    tie = a._largest(np.eye(3, dtype=bool))
    assert tie[0, 0] == 255 and tie.sum() == 255
    assert adapt(p, {**BOX, "detector_confidence": 0.45})[1]["safe"]
    assert not adapt(
        p, {**BOX, "detector_confidence": 0.45, "boxes": [BOX["bbox"]] * 2}
    )[1]["safe"]


def test_prompt():
    assert a.input_size((2048, 1025)) == (768, 384)
    points = a.prompt({"bbox": [0.1, 0.1, 0.4, 0.6]}, (900, 300))[0]["strokes"][0][
        "point"
    ]
    assert [p["x"] for p in points] == pytest.approx([0.3] * 3)
    assert [p["y"] for p in points] == pytest.approx([0.292, 0.4, 0.508])
    with pytest.raises(ValueError, match="TOO_SMALL"):
        a.prompt(BOX, (34, 100))
    with pytest.raises(ValueError, match="CONFIDENCE_LOW"):
        a.prompt({**BOX, "detector_confidence": 0.44}, (100, 100))


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -1, 1.01])
def test_invalid(value):
    p = sample()
    p[0, 0] = value
    with pytest.raises(ValueError, match="FLOAT32"):
        adapt(p)


def test_rejections():
    for options in [{"channels": 2}, {"endian": "big"}]:
        with pytest.raises(ValueError, match="FLOAT32"):
            adapt(sample(), **options)
    p = np.zeros_like(sample())
    with pytest.raises(a.Rejected, match="EMPTY"):
        adapt(p)
    p[0, 0] = 1
    with pytest.raises(a.Rejected, match="CONTOUR_OPEN"):
        adapt(p)
    with pytest.raises(a.Rejected, match="QUALITY_GATE"):
        adapt(np.ones_like(p))


def test_segment_offline(monkeypatch):
    monkeypatch.delenv("FISHPOSE_MAGIC_DIR", raising=False)
    image = Image.new("RGB", (1024, 1024))
    with pytest.raises(RuntimeError, match="BLOCKED_ASSET"):
        a.segment(image, BOX)
    monkeypatch.setattr(a.magic, "_assets", lambda: ({}, "test"))
    monkeypatch.setattr(
        a.android_worker,
        "_run",
        lambda *args: {
            "f32": base64.b64encode(sample().tobytes()),
            "width": 100,
            "height": 100,
        },
    )
    im, e = a.segment(image, BOX)
    assert (
        im.size == image.size and e["input"] == [768, 768] and e["grid"] == [100, 100]
    )
    assert set(im.getchannel("A").tobytes()) == {0, 255}
    json.dumps(e, allow_nan=False)


def test_structure():
    ps = [{"x": x, "y": y, "v": 2} for x, y in [(0.1, 0.5), (0.9, 0.5), (0.5, 0.3)]] + [
        None
    ] * 6
    pred = {"points": ps, "route": "TURN", "turn": 0}
    item = dict(
        BOX,
        width=800,
        height=400,
        id="test",
        instance_version=1,
        mask_version=1,
        prediction=pred,
    )
    st = a.structure(item)
    assert st["decision"]["dorsal_unit_xy"] == [0, -1] and st["decision"][
        "head_unit_xy"
    ] == [-1, 0]
    assert (
        st["k1"]["state"] == "NOT_TRAINED"
        and st["k1"]["prediction"] is None
        and not st["trainable"]
    )
    ps[2] = None
    assert a.structure(item)["decision"]["route"] == "HEAD_ONLY"
    pred["route"] = "REVIEW"
    assert a.structure(item)["decision"]["head_unit_xy"] is None
    assert a.structure(dict(item, blind=True))["points"] == [None] * 9
