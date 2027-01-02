"""D0.2 uses in-memory generated photos, no real identity/network or database."""

import hashlib
import io
import json
from datetime import UTC
from types import SimpleNamespace

import pytest
from PIL import Image

from app.fishpose import source_adapter as adapter
from scripts.fishpose import audit_registry
from scripts.fishpose.audit_fetch import FIXED
from scripts.fishpose.d02 import empty_grant


def photo(orientation=6):
    data = io.BytesIO()
    exif = Image.Exif()
    exif[274] = orientation
    exif[270] = "private synthetic metadata"
    Image.new("RGB", (32, 16), "cyan").save(data, format="JPEG", exif=exif)
    return data.getvalue()


@pytest.fixture
def scope(monkeypatch, tmp_path):
    tmp_path.chmod(0o700)
    monkeypatch.setenv("FISHPOSE_SOURCE_MODE", "approved_readonly")
    monkeypatch.setenv("FISHPOSE_AUDIT_BUCKET", "unit-test")
    monkeypatch.setenv("FISHPOSE_ALLOWED_BATCHES", "batch")
    raw = photo()
    row = {
        "id": "random",
        "generation": "7",
        "object": "raw/batches/batch/images/a.jpg",
        "sha": hashlib.sha256(raw).hexdigest(),
        "width": 16,
        "height": 32,
        "bbox": [0, 0, 1, 1],
        "orientation": 6,
        "frame": "exif_upright_xywh",
        "species": "鳜鱼",
        "species_key": "mandarin_fish",
        "batch_id": "batch",
        "image_id": "photo",
        "md5": "m",
        "source_review_id": "1",
        "group": "old",
        "size": len(raw),
        "split_history": ["train"],
        "multi": False,
        "edge": False,
        "pool_status": "ACTIVE",
        "crop_status": "ACCEPTED",
        "review_policy": adapter.POLICY,
        "traceable": True,
        "scene": "竖提",
    }
    blob = SimpleNamespace(generation=7, md5_hash="m", size=len(raw))
    pins = {
        FIXED[k]: "7" for k in ("pool.csv", "manifest.csv", "bootstrap_manifest.json")
    }
    calls = []

    def get_blob(name, **kw):
        assert name == row["object"] or name in pins
        return blob

    def download(**kw):
        assert kw["if_generation_match"] == 7
        calls.append("get")
        return raw

    blob.download_as_bytes = download
    monkeypatch.setattr(adapter, "_bucket", lambda: SimpleNamespace(get_blob=get_blob))
    db = {
        "image_asset_id": 21,
        "crop_asset_id": 21,
        "review_id": 1,
        "batch_id": "batch",
        "crop_batch": "batch",
        "image_id": "photo",
        "crop_image": "photo",
        "original_name": row["object"],
        "review_status": "approved",
        "truth_species": "鳜鱼",
        "species_name": "鳜鱼",
        "species_key": "mandarin_fish",
        "training_eligible": True,
        "duplicate_of_image_asset_id": None,
        "crop_status": "ACCEPTED",
        "accepted_bbox_json": "[0,0,1,1]",
        "box_updated": "box1",
        "review_updated": "r1",
        "group_id": "group",
    }
    monkeypatch.setattr(adapter, "_live", lambda rows: {"1": db})
    grant = empty_grant(row)
    assert grant["withdrawn"] is None and grant["purpose_fishpose_review"] is None
    grant.update(
        authorized_reviewer_ref="solo",
        purpose_fishpose_review=True,
        withdrawn=False,
        protected=False,
        group_verified=True,
        source_group="group",
        split_history=["train"],
        exposure="unexposed",
        near_duplicate_review="verified",
        review_version="r1",
        box_version="box1",
        image_asset_id=21,
        valid_from="2026-01-01T00:00:00Z",
        valid_until="2099-01-01T00:00:00Z",
        original_license_version="v",
        group_closure_version="v1",
        purpose_version="p",
        rights_authority_ref="owner",
    )
    grants = {
        "schema": "fishpose.access.v1",
        "example_only": False,
        "subject": "solo",
        "snapshot_version": "snap",
        "items": [grant],
    }
    catalog = {
        "schema": "fishpose.catalog.v1",
        "snapshot_version": "snap",
        "bucket": "unit-test",
        "pins": pins,
        "instances": [row],
    }

    def save():
        for setting, doc in [
            ("FISHPOSE_ACCESS_FILE", grants),
            ("FISHPOSE_CATALOG_FILE", catalog),
        ]:
            p = tmp_path / setting
            p.write_text(json.dumps(doc))
            p.chmod(0o600)
            monkeypatch.setenv(setting, str(p))

    save()
    return SimpleNamespace(
        row=row, db=db, grant=grant, grants=grants, save=save, calls=calls, blob=blob
    )


def test_read_and_revocation(scope):
    (record,) = adapter.authorized("solo")
    assert "object" not in record and "sha" not in record
    assert adapter.authorized("guest") == []
    result = adapter.image(record)
    assert result.size == (16, 32) and not result.info and not result.getexif()
    with pytest.raises(PermissionError):
        adapter.image({**record, "id": "different"})
    scope.grant["withdrawn"] = True
    scope.save()
    with pytest.raises(PermissionError):
        adapter.image(record)
    assert scope.calls == ["get"]


@pytest.mark.parametrize(
    "field,value",
    [
        ("valid_until", "2000-01-01T00:00:00Z"),
        ("valid_from", "2098-01-01T00:00:00Z"),
        ("withdrawn", None),
        ("split_history", ["test"]),
        ("split_history", ["train", "val"]),
        ("protected", True),
        ("exposure", "tuned"),
        ("source_version", "stale"),
        ("purpose_fishpose_review", None),
        ("near_duplicate_review", "unknown"),
        ("original_license_version", ""),
    ],
)
def test_rights_fail_closed(scope, field, value):
    scope.grant[field] = value
    scope.save()
    assert adapter.authorized("solo") == [] and not scope.calls


@pytest.mark.parametrize(
    "field,value",
    [
        ("review_updated", "other"),
        ("training_eligible", False),
        ("accepted_bbox_json", "[0,0,0,1]"),
        ("box_updated", "new"),
        ("original_name", "different"),
        ("duplicate_of_image_asset_id", 42),
        ("crop_image", "other"),
    ],
)
def test_registry_change(scope, field, value):
    scope.db[field] = value
    assert not adapter.authorized("solo") and not scope.calls


def test_midflight_revocation(scope):
    (record,) = adapter.authorized("solo")
    fetch = scope.blob.download_as_bytes

    def revoked(**kw):
        data = fetch(**kw)
        scope.grant["withdrawn"] = True
        scope.save()
        return data

    scope.blob.download_as_bytes = revoked
    with pytest.raises(PermissionError):
        adapter.image(record)


def test_wrong_generation_or_template(scope):
    scope.grants["example_only"] = True
    scope.save()
    assert not adapter.authorized("solo")
    scope.grants["example_only"] = False
    scope.save()
    (record,) = adapter.authorized("solo")
    scope.blob.generation = 8
    with pytest.raises(PermissionError):
        adapter.image(record)
    assert not scope.calls


def test_restrict_path(scope):
    for p in [
        "https://example.invalid/file.jpg",
        "raw/batches/batch/images/../private.jpg",
        "raw/batches/other/images/f.jpg",
        "datasets/accepted_pool/images/crop.jpg",
    ]:
        scope.row["object"] = scope.db["original_name"] = p
        scope.grant["source_version"] = adapter.digest(scope.row)
        scope.save()
        assert not adapter.authorized("solo") and not scope.calls


@pytest.mark.parametrize("orientation", range(1, 9))
def test_exif(scope, orientation):
    raw = photo(orientation)
    w, h = (32, 16) if orientation < 5 else (16, 32)
    row = {
        **scope.row,
        "orientation": orientation,
        "size": len(raw),
        "sha": hashlib.sha256(raw).hexdigest(),
        "width": w,
        "height": h,
    }
    assert adapter._decode(raw, row).size == (w, h)


def test_invalid_bytes_and_limits(scope, monkeypatch):
    for raw in (b"not an image", photo()[:64]):
        with pytest.raises(PermissionError, match="invalid_image"):
            adapter._decode(
                raw,
                {**scope.row, "size": len(raw), "sha": hashlib.sha256(raw).hexdigest()},
            )
    monkeypatch.setattr(adapter, "MAX_PIXELS", 2)
    with pytest.raises(PermissionError, match="pixel_limit"):
        adapter._decode(photo(), scope.row)
    monkeypatch.setattr(adapter, "MAX_BYTES", 2)
    with pytest.raises(PermissionError, match="image_size"):
        adapter._decode(photo(), scope.row)


def test_sampling_and_closure():
    rows = []
    for j in range(60):
        rows.append(
            (
                {"scene": adapter.SCENES[j % 6], "id": str(j)},
                {
                    "group": str(j),
                    "sha": str(j),
                    "species_key": "mandarin_fish" if j < 30 else "fish",
                },
                {"source_group": str(j)},
            )
        )
    chosen = adapter._choice(rows)
    assert len(chosen) == 20 and chosen == adapter._choice(rows[::-1])
    assert sum(r["species_key"] == "mandarin_fish" for _, r, _ in chosen) == 8
    assert [sum(x["scene"] == s for x, _, _ in chosen) for s in adapter.SCENES] == list(
        adapter.QUOTAS
    )
    rows[0][2]["frames"] = ["f"]
    rows[1][2].update(frames=["f"], aliases=["a"])
    rows[2][2]["aliases"] = ["a"]
    assert len(adapter._choice(rows[:3])) == 1


def test_read_only_contract(monkeypatch):
    import psycopg

    calls = []

    class DB:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def transaction(self, force_rollback):
            assert force_rollback is True
            return self

        def execute(self, statement, *args):
            calls.append(statement)
            assert statement.strip().split()[0] in {"SHOW", "SET", "SELECT"}
            return self

        def fetchone(self):
            from datetime import datetime

            return {"transaction_read_only": "on", "sampled_at": datetime.now(UTC)}

        def fetchall(self):
            if "information_schema" in calls[-1]:
                return [
                    {"table_name": t, "column_name": k}
                    for t, cols in audit_registry.REQUIRED.items()
                    for k in cols
                ]
            return []

    monkeypatch.setenv("FISHPOSE_AUDIT_READONLY_DSN", "guarded")
    monkeypatch.setattr(psycopg, "connect", lambda *a, **k: DB())
    audit_registry.registry_projection([{"source_review_id": "1"}], targeted=True)
    assert "READ ONLY" in calls[0] and "statement_timeout" in calls[1]
    assert "original_name" in calls[-1] and " OR " not in calls[-1]
