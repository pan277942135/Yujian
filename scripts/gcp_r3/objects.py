"""Pinned range reads, reference inventory and conditional GCS server-side rewrites."""

import base64
import hashlib
import json
import os
from collections import Counter

import google_crc32c
from google.api_core.exceptions import PreconditionFailed

from .data import PREFIXES
from .deferred import validate


def save(path, value):
    tmp = path.with_suffix(".partial")
    tmp.write_text(json.dumps(value, sort_keys=True, ensure_ascii=False))
    tmp.chmod(0o600)
    os.replace(tmp, path)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def meta(blob):
    if not blob.generation or blob.size is None or not blob.crc32c:
        raise ValueError("unverifiable object")
    return [int(blob.generation), int(blob.size), blob.crc32c]


def download(blob, pin, folder):
    generation, size, crc = pin
    path = folder / f"backup-{generation}"
    if path.exists() and path.stat().st_size > size:
        raise ValueError("unexpected partial size")
    with path.open("ab") as out:
        while out.tell() < size:
            start = out.tell()
            end = min(start + 8388608, size)
            chunk = blob.download_as_bytes(
                start=start,
                end=end - 1,
                raw_download=True,
                if_generation_match=generation,
                timeout=90,
                checksum=None,
            )
            if len(chunk) != end - start:
                raise ValueError("incomplete range")
            out.write(chunk)
            out.flush()
    digest = google_crc32c.Checksum()
    with path.open("rb") as stream:
        while chunk := stream.read(1048576):
            digest.update(chunk)
    if base64.b64encode(digest.digest()).decode() != crc:
        path.rename(folder / f"bad-{generation}-{os.urandom(4).hex()}")
        raise ValueError("CRC mismatch")
    return path


def inventory(source, refs):
    rows = {}
    totals = {}
    wanted = set(refs)
    for prefix in (*PREFIXES, "backup", "models"):
        counts = Counter(
            source=0, referenced=0, missing=0, orphan=0, copied=0, skipped=0, conflict=0
        )
        for item in source.list_blobs(prefix=prefix + "/", timeout=60):
            counts["source"] += 1
            if item.name in wanted:
                rows[item.name] = meta(item)
                counts["referenced"] += 1
            elif prefix in PREFIXES:
                counts["orphan"] += 1
        totals[prefix] = counts
    for key in wanted - rows.keys():
        totals[key.split("/")[0]]["missing"] += 1
    return rows, totals


def transfer(source, target, rows, totals, folder, pending=()):
    validate(totals, pending)
    if set(pending).intersection(rows):
        raise ValueError("deferred object present in transfer")
    checkpoint = folder / "rewrite.json"
    progress = json.loads(checkpoint.read_text()) if checkpoint.exists() else {}
    failed = False
    generations = {}
    for key, pin in sorted(rows.items()):
        report = totals[key.split("/")[0]]
        try:
            src = source.get_blob(key)
            if src is None or meta(src) != pin:
                report["conflict"] += 1
                failed = True
                continue
            dest = target.get_blob(key)
            action = "skipped"
            if dest is None:
                action = "copied"
                dest = target.blob(key)
                token = (
                    progress.get("token")
                    if progress.get("key") == key and progress.get("pin") == pin
                    else None
                )
                while True:
                    token, _, _ = dest.rewrite(
                        src,
                        token=token,
                        if_generation_match=0,
                        if_source_generation_match=pin[0],
                    )
                    save(checkpoint, dict(key=key, pin=pin, token=token))
                    if not token:
                        break
                dest.reload()
            if meta(dest)[1:] != pin[1:]:
                raise PreconditionFailed("content mismatch")
            report[action] += 1
            generations[key] = meta(dest)
        except PreconditionFailed:
            report["conflict"] += 1
            failed = True
        except Exception:
            report["failed"] += 1
            failed = True
    save(folder / "objects.json", totals)
    save(folder / "destinations.json", generations)
    if failed or generations.keys() != rows.keys():
        raise ValueError("object drift or incomplete transfer")
    return generations
