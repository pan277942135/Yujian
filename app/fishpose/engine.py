"""Server-side replay of the frozen FishPose R3.1 RGBA rules.

Inputs are the selected instance on an upright working frame. No model is
downloaded and no filename, task identifier or human label enters the kernel.
The caller owns authorization, instance isolation, versioning and persistence.
"""

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore

from PIL import Image, ImageOps

_KERNEL = Path(__file__).with_name("kernel")
_slot = BoundedSemaphore(1)


def node_path() -> str | None:
    """An explicit server runtime takes precedence over optional local tools."""
    configured = os.environ.get("FISHPOSE_NODE")
    if configured:
        return shutil.which(configured)
    if path := shutil.which("node"):
        return path
    # Offline preview with Playwright, which distributes a Node runtime.
    spec = importlib.util.find_spec("playwright")
    if spec and spec.origin:
        return shutil.which(str(Path(spec.origin).parent / "driver" / "node"))
    return None


@lru_cache(maxsize=1)
def build_digest() -> str:
    digest = hashlib.sha256()
    for name in ("kernel.cjs", "rules.cjs", "extra.cjs", "predict.cjs"):
        digest.update(hashlib.sha256((_KERNEL / name).read_bytes()).digest())
    return digest.hexdigest()


def work_image(source: Image.Image) -> tuple[Image.Image, dict]:
    """Orient first and preserve integer dimensions for independent X/Y inversion."""
    orientation = int(source.getexif().get(274, 1))
    if orientation not in range(1, 9):
        raise ValueError("BAD_ORIENTATION")
    upright = ImageOps.exif_transpose(source)
    ratio = min(1, 1280 / max(upright.size))
    size = tuple(int(n * ratio + 0.5) for n in upright.size)
    if min(size) < 16:
        raise ValueError("BAD_FRAME")
    work = upright.convert("RGBA").resize(size, Image.Resampling.LANCZOS)
    return work, {
        "orientation": orientation,
        "rawSize": list(source.size),
        "uprightSize": list(upright.size),
        "workSize": list(work.size),
        "workToUpright": [upright.width / work.width, upright.height / work.height],
    }


def predict(rgba: Image.Image, *, instance_verified: bool = True) -> dict:
    """Return suggestions, not truth. Raises on unusable input, never guesses."""
    if rgba.mode != "RGBA":
        raise ValueError("MASK_REQUIRED")
    if min(rgba.size) < 16 or max(rgba.size) > 1280 or rgba.getexif().get(274, 1) != 1:
        raise ValueError("BAD_FRAME")
    node = node_path()
    if not node:
        raise RuntimeError("BLOCKED_ASSET: Node")
    if not _slot.acquire(timeout=15):
        raise RuntimeError("POSE_BUSY")
    try:
        result = subprocess.run(
            [
                node,
                str(_KERNEL / "predict.cjs"),
                str(rgba.width),
                str(rgba.height),
                "1" if instance_verified else "0",
            ],
            input=rgba.tobytes(),
            capture_output=True,
            check=True,
            timeout=12,
            env={"LANG": "C.UTF-8"},
        )
        prediction = json.loads(result.stdout)
    except (subprocess.SubprocessError, OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("POSE_ERROR") from exc
    finally:
        _slot.release()
    if prediction.get("error"):
        raise ValueError(prediction["error"])
    prediction["algorithm"] = "R3.1"
    prediction["build"] = build_digest()
    return prediction


def fixture(index: int) -> tuple[Image.Image, Image.Image]:
    """Render an isolated synthetic demonstration. Never called as a fallback."""
    from .engine_fixture import draw

    return draw(index)
