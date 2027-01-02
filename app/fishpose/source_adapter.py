"""D1.1 read-only server-side access projection. No registry bootstrap or import-time I/O."""

import hashlib
import io
import json
import os
import re
import stat
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 24 * 1024 * 1024
MAX_PIXELS = 32_000_000
POLICY = "solo_r31_v1"
SCENES = ("横持或平放", "竖提", "斜置弯体透视", "遮挡夹具", "截断出框", "多鱼")
QUOTAS = (4, 4, 4, 3, 3, 2)
MANDARIN = (1, 2, 3, 1, 1, 0)


def digest(value):
    raw = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(raw).hexdigest()


def _private(name):
    p = Path(os.environ[name])
    repo = Path(__file__).resolve().parents[2]
    if (
        not p.is_absolute()
        or p.resolve() != p
        or p.is_relative_to(repo)
        or p.parent.stat().st_mode & 0o077
    ):
        raise PermissionError("private_location")
    with open(
        p,
        "rb",
        opener=lambda path, flags: os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK),
    ) as f:
        s = os.fstat(f.fileno())
        if (
            not stat.S_ISREG(s.st_mode)
            or s.st_nlink != 1
            or s.st_uid != os.getuid()
            or s.st_mode & 0o077
            or s.st_size > 12 * 1024 * 1024
        ):
            raise PermissionError("private_file")
        return json.load(f)


def _stamp(value):
    return datetime.fromisoformat(value)


def _valid(r, subject, grant):
    now = datetime.now(UTC)
    if not (
        grant["authorized_reviewer_ref"] == subject
        and grant["review_policy"] == POLICY
        and grant["purpose_fishpose_review"] is True
        and grant["withdrawn"] is False
        and grant["exposure"] == "unexposed"
        and grant["near_duplicate_review"] == "verified"
        and grant["protected"] is False
        and grant["group_verified"] is True
        and grant["split_history"] == ["train"]
        and r["split_history"] == ["train"]
        and _stamp(grant["valid_from"]) <= now < _stamp(grant["valid_until"])
        and all(
            isinstance(grant[k], str) and grant[k].strip()
            for k in (
                "rights_authority_ref",
                "purpose_version",
                "original_license_version",
                "group_closure_version",
                "source_group",
                "box_version",
                "review_version",
            )
        )
        and grant["instance_ref"] == r["id"]
        and grant["source_version"] == digest(r)
        and grant["object_generation"] == r["generation"]
        and r["pool_status"] == "ACTIVE"
        and r["crop_status"] in {"ACCEPTED", "TRAINING_READY"}
        and r["review_policy"] == POLICY
        and r["traceable"] is True
        and r["batch_id"] in os.environ["FISHPOSE_ALLOWED_BATCHES"].split(",")
        and re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", r["batch_id"])
    ):
        return False
    path = r["object"]
    if (
        not path.startswith("raw/batches/" + r["batch_id"] + "/")
        or not path.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
        or "/images/" not in path
    ):
        return False
    if any(part in {"", ".", ".."} for part in path.split("/")) or any(
        ch in path for ch in "\\%?#\r\n"
    ):
        return False
    from scripts.fishpose.audit import checked_box

    return (
        checked_box(r["bbox"])
        and r["frame"] == "exif_upright_xywh"
        and type(r["width"]) is int
        and type(r["height"]) is int
        and min(r["width"], r["height"]) > 0
        and r["width"] * r["height"] <= MAX_PIXELS
        and 0 < int(r["size"]) <= MAX_BYTES
        and type(r["multi"]) is bool
        and type(r["edge"]) is bool
        and (not r["multi"] or grant.get("target_verified") is True)
    )


def _live(rows):
    from scripts.fishpose.audit_registry import registry_projection

    _, data = registry_projection(rows, targeted=True)
    return {str(i["review_id"]): i for i in data}


def _bucket():
    import google.auth
    from google.cloud.storage import Client

    credentials, project = google.auth.default(
        scopes=["https://www.googleapis.com/auth/devstorage.read_only"]
    )
    return Client(project=project, credentials=credentials).bucket(
        os.environ["FISHPOSE_AUDIT_BUCKET"]
    )


def _match(r, g, db):
    if not db:
        return False
    from scripts.fishpose.audit import checked_box

    box = json.loads(db["accepted_bbox_json"] or "null")
    return (
        str(db["image_asset_id"]) == str(g["image_asset_id"])
        and db["image_asset_id"] == db["crop_asset_id"]
        and (db["batch_id"], db["image_id"])
        == (db["crop_batch"], db["crop_image"])
        == (r["batch_id"], r["image_id"])
        and db["original_name"] == r["object"]
        and db["review_status"] == "approved"
        and db["training_eligible"] is True
        and db["duplicate_of_image_asset_id"] is None
        and db["crop_status"] in {"ACCEPTED", "TRAINING_READY"}
        and db["truth_species"] in (r["species"], r["species_key"])
        and (not db["species_key"] or db["species_key"] == r["species_key"])
        and (not db["species_name"] or db["species_name"] == r["species"])
        and (db["species_key"] or db["species_name"])
        and checked_box(box)
        and box == r["bbox"]
        and str(db["box_updated"]) == g["box_version"]
        and str(db["review_updated"]) == g["review_version"]
    )


def _head(bucket, r):
    obj = bucket.get_blob(r["object"], timeout=5, retry=None)
    if (
        obj is None
        or str(obj.generation) != r["generation"]
        or obj.md5_hash != r["md5"]
        or int(obj.size) != int(r["size"])
    ):
        raise PermissionError("object_drift")
    return obj


def _choice(rows):
    """Fixed quota first, then fill missing scenes. Never overfill 20 or repeat a group."""
    from scripts.fishpose.audit import Components

    closure = Components()
    for _, r, g in rows:
        links = [("historical", r["group"]), ("approved", g["source_group"])]
        for kind in ("upright_pixels", "aliases", "event", "frames", "reviewed_near"):
            links.extend(
                (kind, token)
                for token in g.get(kind, [])
                if isinstance(token, str) and token.strip()
            )
        closure.connect(r["sha"], links)
    seen = set()
    selected = []
    counts = Counter()

    def take(item):
        _rec, r, g = item
        keys = {
            ("origin", closure.find(r["sha"])),
            ("group", r["group"]),
            ("closure", g["source_group"]),
        }
        if keys & seen:
            return
        seen.update(keys)
        selected.append(item)
        counts[r["species_key"] == "mandarin_fish"] += 1

    rows = sorted(rows, key=lambda t: digest([POLICY, t[0]["id"]]))
    for scene, n, m in zip(SCENES, QUOTAS, MANDARIN, strict=True):
        for mandarin, slots in [(True, m), (False, n - m)]:
            limit = counts[mandarin] + slots
            for item in rows:
                if counts[mandarin] >= limit:
                    break
                if (
                    item[0]["scene"] == scene
                    and (item[1]["species_key"] == "mandarin_fish") == mandarin
                ):
                    take(item)
    for item in rows:
        mandarin = item[1]["species_key"] == "mandarin_fish"
        if counts[mandarin] < (8 if mandarin else 12):
            take(item)
    return selected


def _authorized(subject):
    if (
        os.getenv("FISHPOSE_SOURCE_MODE") != "approved_readonly"
        or not subject
        or not isinstance(subject, str)
    ):
        return []
    try:
        grants = _private("FISHPOSE_ACCESS_FILE")
        if (
            grants.get("schema") != "fishpose.access.v1"
            or grants.get("example_only") is not False
            or grants.get("subject") != subject
        ):
            return []
        catalog = _private("FISHPOSE_CATALOG_FILE")
        if (
            catalog["schema"] != "fishpose.catalog.v1"
            or catalog["bucket"] != os.environ["FISHPOSE_AUDIT_BUCKET"]
            or grants["snapshot_version"] != catalog["snapshot_version"]
        ):
            return []
        by_id = {r["id"]: r for r in catalog["instances"]}
        if len(by_id) != len(catalog["instances"]):
            return []
        if len({g["instance_ref"] for g in grants["items"]}) != len(grants["items"]):
            return []
        pairs = []
        for g in grants["items"]:
            try:
                r = by_id[g["instance_ref"]]
                if _valid(r, subject, g):
                    pairs.append((r, g))
            except (KeyError, TypeError, ValueError, AttributeError):
                continue
        if (
            not pairs
            or len(pairs) > 60
            or len({r["id"] for r, g in pairs}) != len(pairs)
        ):
            return []
        live = _live([r for r, g in pairs])
        bucket = _bucket()
        from scripts.fishpose.audit_fetch import FIXED

        expected = {
            FIXED[k] for k in ("pool.csv", "manifest.csv", "bootstrap_manifest.json")
        }
        if set(catalog["pins"]) != expected:
            return []
        for name, gen in catalog["pins"].items():
            head = bucket.get_blob(name, timeout=5, retry=None)
            if head is None or str(head.generation) != gen:
                return []
        rows = []
        for r, g in pairs:
            db = live.get(r["source_review_id"])
            if not _match(r, g, db):
                continue
            try:
                _head(bucket, r)
            except PermissionError:
                continue
            if not _valid(r, subject, g):
                continue
            version = digest(
                [
                    catalog["snapshot_version"],
                    r,
                    g,
                    str(db["group_id"]),
                    db["crop_status"],
                ]
            )
            rec = {
                k: r[k]
                for k in ("id", "species", "bbox", "multi", "edge", "width", "height")
            }
            rec.update(
                version=version,
                group_key=digest(["fp.group.v1", g["source_group"]]),
                scene=r["scene"],
                _subject=subject,
            )
            rows.append((rec, r, g))
        if grants != _private("FISHPOSE_ACCESS_FILE"):
            return []
        return _choice(rows)
    except Exception:  # noqa: BLE001
        # No client-visible paths, account names or registry error details. No stale cache fallback.
        return []


def authorized(subject):
    return [rec for rec, _, _ in _authorized(subject)]


def _fresh(record):
    if isinstance(record, dict):
        for current, row, _ in _authorized(record.get("_subject")):
            if current == record:
                return row
    raise PermissionError("stale_or_denied")


def _decode(raw, r):
    if len(raw) > MAX_BYTES or len(raw) != int(r["size"]):
        raise PermissionError("image_size")
    if hashlib.sha256(raw).hexdigest() != r["sha"]:
        raise PermissionError("content_changed")
    try:
        with Image.open(io.BytesIO(raw), formats=["JPEG", "PNG", "WEBP"]) as im:
            if getattr(im, "n_frames", 1) != 1 or im.width * im.height > MAX_PIXELS:
                raise PermissionError("pixel_limit")
            if im.getexif().get(274, 1) != r["orientation"] or r[
                "orientation"
            ] not in range(1, 9):
                raise PermissionError("orientation_changed")
            upright = ImageOps.exif_transpose(im).convert("RGB")
            if upright.size != (r["width"], r["height"]):
                raise PermissionError("upright_size")
            upright.info.clear()
            return upright
    except PermissionError:
        raise
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
    ) as e:
        raise PermissionError("invalid_image") from e


def image(record):
    """Only a fresh, server-issued record. No user path, URL, or crop resolution."""
    r = _fresh(record)
    obj = _head(_bucket(), r)
    raw = obj.download_as_bytes(
        if_generation_match=int(r["generation"]), timeout=15, retry=None
    )
    result = _decode(raw, r)
    _fresh(record)
    return result
