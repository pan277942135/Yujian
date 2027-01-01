"""Optional registry projection for audit.py. No app imports, credentials or connections on import."""

import json
import os
from collections import Counter

# Deliberately omit image URLs, credentials, reviewer names and free text.
QUERY = """
SELECT a.id AS image_asset_id,a.batch_id,a.image_id,a.review_status,
       a.truth_species,a.training_eligible,a.duplicate_of_image_asset_id,
       a.group_id,b.id AS review_id,b.status AS crop_status,
       b.accepted_bbox_json,b.species_key,b.species_name,
       b.image_asset_id AS crop_asset_id,b.batch_id AS crop_batch,b.image_id AS crop_image
FROM public.image_assets a LEFT JOIN public.batch_crop_reviews b ON a.id=b.image_asset_id
WHERE b.id = ANY(%s) OR (a.review_status='approved' AND trim(a.truth_species)='鳜鱼')
ORDER BY a.id
"""


def registry_projection(pool):
    """Use only an explicitly supplied PostgreSQL read-only connection, never REGISTRY_DB_URL."""
    import psycopg
    from psycopg.rows import dict_row

    url = os.environ.get("FISHPOSE_AUDIT_READONLY_DSN")
    if not url:
        raise ValueError("No read-only registry projection configured")
    with (
        psycopg.connect(
            url, connect_timeout=8, row_factory=dict_row, autocommit=True
        ) as conn,
        conn.transaction(force_rollback=True),
    ):
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        conn.execute("SET LOCAL statement_timeout = '20s'")
        if (
            conn.execute("SHOW transaction_read_only").fetchone()[
                "transaction_read_only"
            ]
            != "on"
        ):
            raise ValueError("Read-only transaction required")
        moment = conn.execute("SELECT CURRENT_TIMESTAMP AS sampled_at").fetchone()[
            "sampled_at"
        ]
        rows = conn.execute(
            QUERY, ([int(x["source_review_id"]) for x in pool],)
        ).fetchall()
    return moment.isoformat(), rows


def reconcile(pool, rows):
    """History checks only. These fields alone never establish FishPose use rights."""
    index = {str(x["review_id"]): x for x in rows if x["review_id"] is not None}
    if len(index) != sum(x["review_id"] is not None for x in rows):
        raise ValueError("Duplicate review in live projection")
    counts = Counter()
    groups = {}
    for x in pool:
        r = index.get(x["source_review_id"])
        if r is None:
            counts["missing_live_review"] += 1
            continue
        if (
            r["image_asset_id"] != r["crop_asset_id"]
            or (r["batch_id"], r["image_id"]) != (r["crop_batch"], r["crop_image"])
            or (x["batch_id"], x["image_id"]) != (r["batch_id"], r["image_id"])
        ):
            counts["join_mismatch"] += 1
            continue
        if r.get("group_id"):
            groups[x["sha"]] = r["group_id"]
        if (
            r["review_status"] != "approved"
            or r["training_eligible"] is not True
            or r["duplicate_of_image_asset_id"] is not None
        ):
            counts["ineligible"] += 1
        elif (
            (r["truth_species"] or "").strip()
            not in {x["species_name"], x["species_key"]}
            or (r["species_key"] and r["species_key"] != x["species_key"])
            or (r["species_name"] and r["species_name"] != x["species_name"])
        ):
            counts["species_conflict"] += 1
        elif r["crop_status"] not in {"ACCEPTED", "TRAINING_READY"} or json.loads(
            r["accepted_bbox_json"] or "null"
        ) != json.loads(x["accepted_bbox"]):
            counts["bbox_drift"] += 1
        else:
            counts["live_fields_match"] += 1
    counts["approved_mandarin"] = sum(
        r["review_status"] == "approved"
        and (r["truth_species"] or "").strip() == "鳜鱼"
        for r in rows
    )
    return dict(counts), groups
