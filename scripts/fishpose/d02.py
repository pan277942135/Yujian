"""Read only pinned historical metadata. Produce a private catalog and deny-by-default checklist.

Run from the repository root with python -B -m scripts.fishpose.d02.
This process cannot fetch image bytes or approve a right.
"""

import argparse
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

from app.fishpose.source_adapter import POLICY, SCENES, digest
from scripts.fishpose.audit import (
    MANDARIN,
    ORIGINAL,
    group_history,
    historical_audit,
    load,
    object_name,
    require,
    traceable,
    waterfall,
)
from scripts.fishpose.audit_registry import reconcile, registry_projection

ORDER = (
    "cross_split",
    "species_conflict",
    "species_scope",
    "ambiguous_instance",
    "all_touch",
    "no_traceable_uncut",
    "same_component",
)


def scene(row):
    if row["multi"]:
        return SCENES[5]
    if row["edge"]:
        return SCENES[4]
    _, _, w, h = row["bbox"]
    ratio = w * row["width"] / (h * row["height"])
    return SCENES[0] if ratio >= 1.6 else SCENES[1] if ratio <= 0.625 else SCENES[2]


def stages(pool, ledger):
    boxes = {x["sha"]: len(x["det"]["boxes"]) for x in pool}
    output = {}

    def stat(rows):
        return [
            len(rows),
            sum(boxes[x["source"]] for x in rows),
            len({x["group"] for x in rows}),
            sum(x["species"] == MANDARIN for x in rows),
        ]

    output["initial"] = stat(ledger)
    for cause in ORDER:
        ledger = [x for x in ledger if x["historical_primary"] != cause]
        output[cause] = stat(ledger)
    for split in ("train", "val", "test"):
        output[split] = stat([x for x in ledger if x["historical_split"] == split])
    return output


def make_record(x, entry, inventory):
    name = object_name(x[ORIGINAL])
    obj = inventory[name]
    det = x["det"]
    row = {
        "id": digest(["fp.instance.v1", x["sha"], x["source_review_id"]])[:32],
        "sha": x["sha"],
        "group": entry["group"],
        "source_review_id": x["source_review_id"],
        "image_id": x["image_id"],
        "batch_id": x["batch_id"],
        "object": name,
        "md5": obj["md5Hash"],
        "generation": obj["generation"],
        "size": obj["size"],
        "width": det["width"],
        "height": det["height"],
        "orientation": det["exif_orientation"],
        "species": x["species_name"],
        "species_key": x["species_key"],
        "bbox": json.loads(x["accepted_bbox"]),
        "multi": len(det["boxes"]) > 1,
        "edge": x["crop_clipped"] == "true",
        "frame": "exif_upright_xywh",
        "review_policy": POLICY,
        "traceable": traceable(x),
        "pool_status": x["pool_status"],
        "crop_status": x["review_status"],
        "split_history": [entry["historical_split"]],
        "pool_updated_at": x["pool_updated_at"],
    }
    row["scene"] = scene(row)
    return row


def empty_grant(r):
    keys = (
        "purpose_fishpose_review",
        "rights_authority_ref",
        "original_license_version",
        "valid_from",
        "valid_until",
        "withdrawn",
        "exposure",
        "near_duplicate_review",
        "protected",
        "group_verified",
        "group_closure_version",
        "source_group",
        "split_history",
        "image_asset_id",
        "review_version",
        "box_version",
        "purpose_version",
        "authorized_reviewer_ref",
        "target_verified",
    )
    return dict.fromkeys(keys) | {
        "source_version": digest(r),
        "instance_ref": r["id"],
        "object_generation": r["generation"],
        "review_policy": POLICY,
    }


def build(path, baseline, bucket, live=False):
    pool, cls, summary = historical_audit(path, baseline)
    if live:
        sampled, data = registry_projection(pool)
        status, _ = reconcile(pool, data)
        retained = {
            (x["batch_id"], x["image_id"]) for x in pool if x["species_key"] == MANDARIN
        }
        excluded = set(
            load(path / "execution_metadata.json")["apply"][
                "newly_excluded_image_asset_ids"
            ]
        )
        baseline_gui = retained | {
            (x["batch_id"], x["image_id"])
            for group in load(path / "cleanup_plan.json")["groups"]
            for x in group["members"]
            if x["review_status"] == "approved"
            and x["truth_species"] == "鳜鱼"
            and x["image_asset_id"] in excluded
        }
        current = {
            (x["batch_id"], x["image_id"])
            for x in data
            if x["review_status"] == "approved"
            and (x["truth_species"] or "").strip() == "鳜鱼"
        }
        status["approved_mandarin_join_rows"] = status["approved_mandarin"]
        status["approved_mandarin"] = len(current)
        summary["live_registry"] = {
            "sampled": sampled,
            "fields": status,
            "added_since_historical": len(current - baseline_gui),
            "removed_since_historical": len(baseline_gui - current),
            "retained_no_longer_approved": len(retained - current),
        }
    require(
        all(x[ORIGINAL].startswith("gs://" + bucket + "/raw/batches/") for x in pool),
        "original outside configured bucket",
    )
    groups = group_history(pool, cls, load(path / "sources.json"))
    stats, ledger = waterfall(pool, groups)
    summary["all"] = stats
    summary["mandarin"] = waterfall(
        [r for r in pool if r["species_key"] == MANDARIN], groups
    )[0]
    summary["funnel"] = stages(pool, ledger)
    index = {x["source"]: x for x in ledger}
    inventory = {x["name"]: x for x in load(path / "obj.json")}
    seen = defaultdict(set)
    for r in pool + cls:
        for key in ("source_url", "image_url", "tid", "phash", "note_id", "group_id"):
            if token := r["link"].get(key):
                seen[key, token].add(r["orig"])
    summary["links_max"] = {
        k: max((len(v) for (key, _), v in seen.items() if key == k), default=0)
        for k in {k for k, _ in seen}
    }
    # Sensitivity analysis only. Never use this graph when selecting the pilot.
    g = type(groups)(list)
    from scripts.fishpose.audit import Components

    alt = Components()
    for r in pool + cls:
        alt.connect(
            r["orig"],
            [("crop", r["crop"])]
            + [("det", v) for v in r.get("det", {}).get("source_group_ids", [])]
            + [
                (k, r["link"].get(k))
                for k in ("image_url", "tid", "phash", "note_id", "group_id")
            ],
        )
    for r in pool + cls:
        g[alt.find(r["orig"])].append(r)
    split_map = {
        k: {v["split"] for v in rows} | {v["det"]["split"] for v in rows if "det" in v}
        for k, rows in g.items()
    }
    summary["if_no_page_grouping"] = dict(
        Counter(
            next(iter(s)) if len(s) == 1 else "mixed"
            for s in [split_map[alt.find(o)] for o in {r["orig"] for r in pool}]
        )
    )
    eligible = []
    for r in pool:
        entry = index[r["sha"]]
        if entry["historical_split"] != "train" or not traceable(r):
            continue
        if entry["historical_primary"] not in (
            "historical_candidate",
            "all_touch",
            "ambiguous_instance",
        ):
            continue
        if (
            entry["historical_primary"] == "historical_candidate"
            and r["crop_clipped"] == "true"
        ):
            continue
        eligible.append(make_record(r, entry, inventory))
    # At most one selected instance per image and per group. No permission is implied.
    candidates = {}
    for row in sorted(eligible, key=lambda x: digest([POLICY, x["id"]])):
        candidates.setdefault(row["group"], row)
    records = list(candidates.values())
    summary["provisional_scene"] = dict(Counter(x["scene"] for x in records))
    summary["provisional_mandarin"] = dict(
        Counter(x["scene"] for x in records if x["species_key"] == MANDARIN)
    )
    pins = {
        k: v["generation"]
        for k, v in inventory.items()
        if k
        in (
            "datasets/accepted_pool/manifest.csv",
            "datasets/DS_M1_v1.1/manifest.csv",
            "detector-datasets/DET_DS_v0.3/bootstrap_manifest.json",
        )
    }
    require(len(pins) == 3, "missing snapshot generation")
    version = digest([baseline["accepted"], baseline["manifest"], pins, records])
    catalog = {
        "schema": "fishpose.catalog.v1",
        "bucket": bucket,
        "snapshot_version": version,
        "instances": records,
        "pins": pins,
    }
    template = {
        "schema": "fishpose.access.v1",
        "example_only": True,
        "snapshot_version": version,
        "subject": None,
        "items": [empty_grant(r) for r in records],
    }
    return summary, catalog, template


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("--live-registry", action="store_true")
    parser.add_argument(
        "--prepare",
        action="store_true",
        help="write new private catalog and unapproved template, never overwrite",
    )
    args = parser.parse_args()
    folder = args.snapshot.resolve()
    require(
        not folder.is_relative_to(Path(__file__).resolve().parents[2])
        and not folder.stat().st_mode & 0o077,
        "private directory required",
    )
    report, catalog, template = build(
        folder,
        load(args.baseline),
        os.environ["FISHPOSE_AUDIT_BUCKET"],
        args.live_registry,
    )
    if args.prepare:
        for name, data in [
            ("catalog.json", catalog),
            ("access.example.json", template),
        ]:
            with (folder / name).open("x") as f:
                json.dump(data, f)
    print(json.dumps(report, indent=2, ensure_ascii=False))
