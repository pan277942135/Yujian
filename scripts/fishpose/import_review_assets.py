"""Offline import from the owner's R3.1 pack. No HTML execution or photo extraction."""

import argparse
import base64
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil

from app.fishpose.engine_magic import _KEY, _SHA

BLOBS = {
    "mpjs": ("vision_bundle.js", 168259, "75fe3a1338859a4537546104d5eceaaab01ccbb3fe85323d9667cdcd8dd3c47f"),
    "loader": ("vision_wasm_internal.js", 345233, "67b4ad679449712b3711f2979a580f893980e05e6ccec74c89149094387ed8b4"),
    "mpbin": ("vision_wasm_internal.wasm", 13793926, "19a52123f13011bc106556d5c40f5deda922e01220ebb9acca9b2c7292bd0122"),
    "model": (None, 30525312, _SHA),
}


def read_blob(html, key, limit):
    tag = b'id="asset-' + key.encode() + b'"'
    if html.count(tag) != 1:
        raise ValueError("Missing or ambiguous asset")
    start = html.index(b">", html.index(tag)) + 1
    data = base64.b64decode(html[start:html.index(b"<", start)], validate=True)
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
        raw = stream.read(limit + 1)
    if not raw or len(raw) > limit:
        raise ValueError("Unexpected size")
    return raw


def verify_manifest(raw, pin):
    if not re.fullmatch("[a-f0-9]{64}", pin) or hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError("Untrusted manifest")
    approved = json.loads(raw)
    if approved["runtime"] != _KEY or approved["licensed"] is not True:
        raise ValueError("Runtime not approved")
    for name, _, digest in BLOBS.values():
        if name and approved["sha256"][name] != digest:
            raise ValueError("Unexpected runtime")


def install(source, dest, manifest, pin):
    raw = manifest.read_bytes()
    verify_manifest(raw, pin)
    if source.stat().st_size > 96 * 1024 * 1024:
        raise ValueError("Oversize source")
    html = source.read_bytes()
    if not dest.is_absolute() or dest.resolve() != dest or dest.is_relative_to(Path.cwd()):
        raise ValueError("Use a new absolute private path outside the checkout")
    dest.mkdir(mode=0o700)
    try:
        for key, (name, size, digest) in BLOBS.items():
            data = read_blob(html, key, size)
            if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("Asset mismatch")
            if name:
                (dest / name).write_bytes(data)
            else:
                for i in range(4):
                    (dest / f"magic_touch_v2_int8.task.part-{i:02d}").write_bytes(
                        data[i * size // 4:(i + 1) * size // 4]
                    )
        (dest / "NOTICE.txt").write_bytes(read_blob(html, "notices", 4000000))
        (dest / "manifest.json").write_bytes(raw)
    except BaseException:
        shutil.rmtree(dest)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("approved_manifest", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    install(args.source, args.destination, args.approved_manifest,
            os.environ["FISHPOSE_MAGIC_MANIFEST_SHA256"])
    print("ASSETS_VERIFIED")
