"""Offline equivalence checks. No user images or external storage access."""

import base64
import io
import math
import os
from pathlib import Path
from zipfile import ZipFile

import pytest
from PIL import Image, ImageDraw

from app.fishpose import engine

ROOT = Path(__file__).resolve().parents[2]
KIT = ROOT / "docs/fishpose/FISHPOSE_K1_D1/FISHPOSE_K1_D1_Kit.zip"
KERNEL = ROOT / "app/fishpose/kernel"


def test_frozen_kernel_and_projection():
    with ZipFile(KIT) as z:

        def read(name):
            return z.read("FISHPOSE_K1_D1/reference/" + name).decode()

        kernel = (
            read("Review_Synthetic.html")
            .split("/*R31_BEGIN*/")[1]
            .split("/*R31_END*/")[0]
        )
        assert (
            KERNEL / "kernel.cjs"
        ).read_text() == kernel + "\nmodule.exports = kernel;\n"
        assert (KERNEL / "extra.cjs").read_text() == read("extra.cjs")
        rules = (KERNEL / "rules.cjs").read_text()
        js = read("review.js")
        for begin, end in [
            ("function classify(", "const dir="),
            ("function candidate(", "function bitmap("),
            ("function largest(", "function processMask("),
            ("function truthFrom(", "function cocoData("),
            ("const none=", "function angle("),
        ]:
            assert js[js.index(begin) : js.index(end)].strip() in rules


@pytest.mark.parametrize("orientation", range(1, 9))
def test_exif_once(orientation):
    src = Image.new("RGB", (1601, 608))
    ImageDraw.Draw(src).rectangle((0, 0, 350, 350), fill="white")
    src.getexif()[274] = orientation
    work, meta = engine.work_image(src)
    assert work.size == ((1280, 486) if orientation < 5 else (486, 1280))
    expected = [0, 1, 3, 2, 0, 1, 3, 2][orientation - 1]
    corners = [
        work.getpixel((x, y))[0]
        for y in (0, work.height - 1)
        for x in (0, work.width - 1)
    ]
    assert corners[expected] == 255 and sum(corners) == 255
    assert work.getexif().get(274, 1) == 1
    assert engine.work_image(work)[0].tobytes() == work.tobytes()
    for n, f, N in zip(work.size, meta["workToUpright"], meta["uprightSize"]):
        assert n * f == pytest.approx(N)


def test_no_guesses_without_mask_or_runtime(monkeypatch):
    photo, mask = engine.fixture(0)
    with pytest.raises(ValueError, match="MASK_REQUIRED"):
        engine.predict(photo)
    monkeypatch.setenv("FISHPOSE_NODE", "/no-such-fishpose-runtime")
    with pytest.raises(RuntimeError, match="BLOCKED_ASSET"):
        engine.predict(mask)


@pytest.mark.skipif(not engine.node_path(), reason="R3.1 requires a local Node runtime")
def test_practice_predictions():
    p = [engine.predict(engine.fixture(i)[1]) for i in range(6)]
    for a in p:
        assert len(a["f"]) == 108 and len(a["z"]) == 176 and len(a["points"]) == 9
        assert a["params"] == [1, 1, 0.28, 0.21]
        assert list(a["versions"]) == ["r036", "r2", "r3", "r31"]
    for a in p[:4]:
        assert a["route"] == "TURN" and not a["risks"]
        assert a["origins"] == ["r31"] * 3 + [
            "eye_consensus",
            None,
            None,
            "peduncle_section",
            None,
            "opposite_contour",
        ]
    assert p[4]["edges"] == 2 and not p[4]["points"][1] and "EDGE" in p[4]["risks"]
    assert (
        p[5]["route"] == "REVIEW" and p[5]["turn"] is None and not any(p[5]["points"])
    )
    single = engine.fixture(0)[1]
    uncertain = engine.predict(single, instance_verified=False)
    assert "UNVERIFIED_INSTANCE" in uncertain["risks"] and not any(
        uncertain["points"][3:]
    )
    ImageDraw.Draw(single).rectangle((0, 0, 90, 90), fill=(255, 255, 255, 130))
    fragmented = engine.predict(single)
    assert fragmented["retention"] < 0.92 and "FRAGMENTED" in fragmented["risks"]
    assert not any(fragmented["points"][3:])
    for alpha in (0, 129, 255):
        with pytest.raises(ValueError, match="SEG_EMPTY"):
            engine.predict(Image.new("RGBA", (52, 75), (10, 20, 30, alpha)))


def test_same_rgba(tmp_path):
    """Opt in because the console CI need not install a system Chromium."""
    if not os.environ.get("FISHPOSE_PARITY"):
        pytest.skip(
            "Set FISHPOSE_PARITY=1 and CHROMIUM_BIN for six-case browser replay"
        )
    from playwright.sync_api import sync_playwright

    html = tmp_path / "reference.html"
    with ZipFile(KIT) as z:
        html.write_bytes(z.read("FISHPOSE_K1_D1/reference/Review_Synthetic.html"))
    max_angle = max_position = 0
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_BIN") or None)
        page = b.new_page()
        page.route("http://**/*", lambda r: r.abort())
        page.route("https://**/*", lambda r: r.abort())
        page.goto(html.as_uri())
        page.wait_for_function("!busy && rows.length===6", timeout=60000)
        for i in range(6):
            row = page.evaluate(
                """i => {
                const {photo,w,h,r1,r2,r3,r31,pre,mask}=rows[i]
                const u=photo.getContext('2d').getImageData(0,0,w,h).data
                let s=''
                for(let n=0;n<u.length;n+=8192)s+=String.fromCharCode(...u.subarray(n,n+8192))
                return {w,h,r1,r2,r3,r31,pre,mask,data:btoa(s)}
            }""",
                i,
            )
            im = Image.frombytes(
                "RGBA", (row["w"], row["h"]), base64.b64decode(row["data"])
            )
            server = engine.predict(im)
            assert server["mask"] == row["mask"]
            for ver, out in server["versions"].items():
                demo = row["r1" if ver == "r036" else ver]
                for key in ("route", "why", "h", "d"):
                    assert out[key] == demo[key], (i, ver, key)
                if demo["turn"] is None:
                    assert out["turn"] is None
                else:
                    delta = abs(
                        (math.degrees(demo["turn"]) - out["turn"] + 180) % 360 - 180
                    )
                    max_angle = max(max_angle, delta)
                    assert delta <= 0.1
            for demo, actual in zip(row["pre"][:3], server["points"][:3]):
                if not demo:
                    assert actual is None
                else:
                    delta = math.hypot(
                        (demo[0] - actual["x"]) * im.width,
                        (demo[1] - actual["y"]) * im.height,
                    )
                    max_position = max(max_position, delta)
                    assert delta <= 1
            data = io.BytesIO()
            im.save(data, format="PNG")
            assert Image.open(io.BytesIO(data.getvalue())).tobytes() == im.tobytes()
        b.close()
    print(
        f"6 RGBA masks, 24 votes, max angle delta {max_angle} deg, position {max_position} px"
    )


def test_magic_prompts_and_missing_runtime(monkeypatch):
    from app.fishpose.engine_magic import prompt, segment

    boxes = [[0.1, 0.1, 0.8, 0.4], [0.2, 0.2, 0.25, 0.5]]
    for sel, (horizontal, vertical) in enumerate(
        [([0.356, 0.5, 0.644], [0.3] * 3), ([0.325] * 3, [0.36, 0.45, 0.54])]
    ):
        p = prompt(boxes, sel)
        assert p["manual"] and p["sel"] == sel
        assert all("score" not in b for b in p["boxes"])
        stroke = p["strokes"][0]
        assert [v["x"] for v in stroke["point"]] == pytest.approx(horizontal)
        assert [v["y"] for v in stroke["point"]] == pytest.approx(vertical)
    with pytest.raises(ValueError, match="INVALID_SELECTION"):
        prompt(boxes, -1)
    with pytest.raises(ValueError, match="INVALID_BOX"):
        prompt([[0.1, 0.2, 0.7, 0.9]], 0)
    monkeypatch.delenv("FISHPOSE_MAGIC_DIR", raising=False)
    with pytest.raises(RuntimeError, match="BLOCKED_ASSET"):
        segment(engine.fixture(0)[0], boxes, 1)


@pytest.mark.skipif(not os.getenv("FISHPOSE_PARITY"), reason="Requires Chromium")
def test_worker_transport_only():
    """Use an existing synthetic alpha for offline IPC. No actual model is invoked."""
    from app.fishpose.engine_magic import _run, prompt

    fixture = engine.fixture(2)[1]
    args = prompt([[0, 0, 0.1, 0.1], [0.1, 0.2, 0.8, 0.7]], 1)
    fake = b"""self.Vision = {InteractiveSegmenter:{createFromOptions:async()=>({
        setImage(im){this.im=im},
        segment(strokes){
          if (strokes.length!==1 || strokes[0].point.length!==3)throw Error()
          const {data,width,height}=this.im
          const result=Float32Array.from({length:width*height},(_,i)=>data[4*i+3]/255)
          return {width,height,getAsFloat32Array:()=>result,close(){}}
        }
    })}}"""
    res = _run(fixture, args, {"mpjs": fake, "mpbin": b"", "loader": b"", "model": b""})
    assert base64.b64decode(res["alpha"]) == fixture.getchannel("A").tobytes()
