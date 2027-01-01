"""FishPose D0.1. Reconcile local *metadata*, never fetch pixels or promote candidates.

Pass a private snapshot directory and the kit's tools/baseline.json. The optional
per-content ledger stays with the snapshot. Output on stdout is aggregate only.
"""

import argparse
import base64
import csv
import hashlib
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

ORIGINAL = "source_image_gcs_uri"
CROP = "gcs_uri"
MANDARIN = "mandarin_fish"
SPLITS = {"train", "val", "test"}
LINKS = ("source_url", "image_url", "tid", "note_id", "phash", "group_id")
TRACE = ("source_url", "tid", "note_id", "group_id")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def csv_rows(file):
    with file.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load(file):
    return json.loads(file.read_bytes())


def canonical(value):
    return digest(value.strip().encode()) if value and value.strip() else ""


def object_name(uri):
    require(
        uri.startswith("gs://") and len(uri.split("/", 3)) == 4, "bad GCS reference"
    )
    return uri.split("/", 3)[3]


class Components:
    """Union tokens by namespace. Never connect empty / unknown values."""

    def __init__(self):
        self.parent = {}

    def find(self, key):
        self.parent.setdefault(key, key)
        while key != self.parent[key]:
            self.parent[key] = self.parent[self.parent[key]]
            key = self.parent[key]
        return key

    def connect(self, content, values):
        for name, value in values:
            if value:
                self.parent[self.find((name, value))] = self.find(content)


def source_matcher(sources):
    main, aux = defaultdict(list), defaultdict(list)
    for name, rows in sources.items():
        batch = name.split("/")[2]
        primary = name.endswith("/metadata/fish_manifest.csv")
        keys = (
            ("md5", "hash_md5", "image_path", "filename", "file_name", "image_id")
            if primary
            else ("sha256", "image_id", "file_name")
        )
        for row in rows:
            for key in keys:
                if row.get(key):
                    (main if primary else aux)[batch, key, row[key]].append(row)

    def match(row):
        b = row["batch_id"]
        path = row[ORIGINAL].split(b + "/")[-1]
        leaf = path.split("/")[-1]
        md5 = canonical(base64.b64decode(row["orig"], validate=True).hex())
        found = {}
        for key, val in [
            ("md5", md5),
            ("hash_md5", md5),
            ("image_path", canonical(path)),
            ("file_name", path),
            ("file_name", leaf),
            ("filename", canonical(leaf)),
            ("image_id", row["image_id"]),
        ]:
            hits = main.get((b, key, val), [])
            if len(hits) == 1:
                found = hits[0]
                break
        for key, val in [
            ("sha256", row.get("sha")),
            ("image_id", row["image_id"]),
            ("file_name", leaf),
        ]:
            hits = aux.get((b, key, val), [])
            if len(hits) == 1 and (
                key == "sha256"
                or not hits[0].get("image_id")
                or hits[0]["image_id"] == row["image_id"]
            ):
                return {
                    **{i: j for i, j in hits[0].items() if j},
                    **{i: j for i, j in found.items() if j},
                }
        return found

    return match


def checked_box(box):
    if (
        not isinstance(box, list)
        or len(box) != 4
        or any(type(a) not in (int, float) for a in box)
    ):
        return False
    x, y, w, h = box
    return (
        0 <= x < 1
        and 0 <= y < 1
        and w > 0
        and h > 0
        and x + w <= 1.00001
        and y + h <= 1.00001
    )


def historical_audit(path, base):
    pool = csv_rows(path / "pool.csv")
    cls = csv_rows(path / "manifest.csv")
    ds = load(path / "bootstrap_manifest.json")
    report = load(path / "bootstrap_report.json")
    meta = load(path / "metadata.json")
    freeze = load(path / "freeze_report.json")
    excluded = load(path / "execution_metadata.json")
    plan = load(path / "cleanup_plan.json")
    inventory = {r["name"]: r for r in load(path / "obj.json")}
    require(
        digest((path / "pool.csv").read_bytes())
        == base["accepted"]
        == report["source_manifest_sha256"],
        "pool drift",
    )
    require(
        digest((path / "metadata.json").read_bytes())
        == report["source_metadata_sha256"],
        "pool metadata drift",
    )
    require(
        digest((path / "bootstrap_manifest.json").read_bytes())
        == base["manifest"]
        == report["manifest_sha256"],
        "DET drift",
    )
    require(
        report["dataset_version"] == base["dataset"]
        and report["archive_sha256"] == base["archive"],
        "DET report mismatch",
    )
    require(
        freeze["dataset_version"] == "DS_M1_v1.1"
        and len(cls) == freeze["training_input_count"],
        "classification snapshot mismatch",
    )
    require(
        len(
            {
                digest((path / f).read_bytes())
                for f in ["manifest.csv", "manifest_all.csv", "training_manifest.csv"]
            }
        )
        == 1,
        "classification index mismatch",
    )
    require(
        len(pool)
        == meta["accepted_pool_count"]
        == report["source_accepted_bbox_record_count"],
        "pool denominator mismatch",
    )
    require(
        digest((path / "cleanup_plan.json").read_bytes())
        == excluded["cleanup_plan_sha256"]
        and excluded["status"] == "COMPLETE"
        and excluded["apply"]["status"] == "APPLIED",
        "cleanup audit mismatch",
    )
    held = report["held_out_sha256"]
    require(
        len(held) == len(set(held)) == 9
        and digest("\n".join(sorted(held)).encode()) == base["held_out_index_sha256"],
        "held-out baseline mismatch",
    )
    require(
        len({r["source_image_sha256"] for r in ds}) == len(ds)
        and not {r["source_image_sha256"] for r in ds}.intersection(held),
        "DET duplicate or protected",
    )
    det = {}
    for row in ds:
        if row["fish_present"]:
            for v in row["review_provenance"]:
                key = str(v["review_record_id"])
                require(key not in det, "duplicate detection review")
                det[key] = (row, v)
    require(len(det) == len(pool), "missing detection linkage")

    def md(uri):
        item = inventory.get(object_name(uri))
        require(
            item
            and item.get("generation")
            and item.get("md5Hash")
            and int(item["size"]) > 0,
            "unresolved object metadata",
        )
        return item["md5Hash"]

    def image_key(x):
        return (x["batch_id"], x["image_id"])

    by_review = {}
    sha_by_orig = {}
    for rows in (pool, cls):
        require(
            len(rows)
            == len({image_key(x) for x in rows})
            == len({x["source_review_id"] for x in rows}),
            "ambiguous pool key",
        )
        for x in rows:
            x["orig"] = md(x[ORIGINAL])
            x["crop"] = md(x[CROP])
            require(
                x["split"] in SPLITS and checked_box(json.loads(x["accepted_bbox"])),
                "split or bbox invalid",
            )
            record = x["source_review_id"]
            if rows is pool:
                detrow, review = det[record]
                require(
                    x["pool_status"] == "ACTIVE"
                    and x["review_status"] in {"ACCEPTED", "TRAINING_READY"}
                    and x["bbox_source"] == "accepted_bbox",
                    "review ineligible",
                )
                require(
                    x[ORIGINAL] in detrow["source_uris"]
                    and json.loads(x["accepted_bbox"]) == review["accepted_bbox_xywh"]
                    and json.loads(x["source_size"])
                    == [detrow["width"], detrow["height"]],
                    "DET provenance mismatch",
                )
                require(
                    "database_training_eligible=true"
                    in detrow["training_eligibility_basis"]
                    and "ImageAsset.review_status=approved"
                    in detrow["training_eligibility_basis"],
                    "eligibility unknown at freeze",
                )
                x["det"] = detrow
                x["sha"] = detrow["source_image_sha256"]
                require(
                    sha_by_orig.setdefault(x["orig"], x["sha"]) == x["sha"],
                    "source hash mismatch",
                )
                by_review[record] = x
            elif record in by_review:
                old = by_review[record]
                require(
                    all(
                        x[k] == old[k]
                        for k in [
                            "image_id",
                            "batch_id",
                            "pool_key",
                            "accepted_bbox",
                            "species_name",
                            "split",
                            ORIGINAL,
                            "crop",
                        ]
                    ),
                    "shared record changed",
                )
                x["sha"] = old["sha"]
    require(
        len(sha_by_orig)
        == len(set(sha_by_orig.values()))
        == report["unique_positive_images"],
        "source denominator drift",
    )
    frozen_only = {x["orig"] for x in cls} - set(sha_by_orig)
    gui = [x for x in pool if x["species_key"] == MANDARIN]
    old_gui = [x for x in cls if x["species_key"] == MANDARIN]
    excluded_ids = set(excluded["apply"]["newly_excluded_image_asset_ids"])
    duplicates = [
        x
        for y in plan["groups"]
        for x in y["members"]
        if x["truth_species"] == "鳜鱼"
        and x["review_status"] == "approved"
        and x["image_asset_id"] in excluded_ids
    ]
    keep = {image_key(x) for x in gui}
    lost = {image_key(x) for x in duplicates}
    covered = {md(x[CROP]) for x in duplicates}
    require(
        not keep & lost
        and not covered - {x["orig"] for x in gui}
        and all(x["accepted_bbox"] and x["accepted_pool_source"] for x in duplicates),
        "historical exclusions need investigation",
    )
    summary = {
        "pool": len(pool),
        "classification": len(cls),
        "classified_only_contents": len(frozen_only),
        "shared_review_ids": sum(x["source_review_id"] in by_review for x in cls),
        "unique_contents": len(sha_by_orig),
        "historical_reconstructed": len(keep | lost),
        "retained": len(keep),
        "excluded": len(lost),
        "covered": len(covered),
        "excluded_in_classification": len({image_key(x) for x in old_gui} & lost),
        "held_out_overlap": 0,
        "live_registry": "NOT_CONNECTED",
    }
    return pool, cls, summary


def group_history(pool, cls, sources):
    match = source_matcher(sources)
    graph = Components()
    for row in pool + cls:
        row["link"] = match(row)
        graph.connect(
            row["orig"],
            [("crop", row["crop"])]
            + [("det", k) for k in row.get("det", {}).get("source_group_ids", [])]
            + [(k, row["link"].get(k)) for k in LINKS],
        )
    all_rows = defaultdict(list)
    for row in pool + cls:
        row["group"] = graph.find(row["orig"])
        all_rows[row["group"]].append(row)
    return all_rows


def traceable(row):
    return any(row["link"].get(k) for k in TRACE)


def waterfall(target, all_rows):
    """Count one row per source, a single primary cause and every overlapping flag."""
    groups = defaultdict(list)
    for row in target:
        groups[row["group"]].append(row)
    ledger = []
    primary, overlap, retained, groups_split, raw_split, records_split = (
        Counter() for _ in range(6)
    )
    boxes_split = Counter()
    for group, rows in groups.items():
        linked = all_rows[group]
        splits = {x["split"] for x in linked} | {
            x["det"]["split"] for x in linked if "det" in x
        }
        split = next(iter(splits)) if len(splits) == 1 else "conflict"
        groups_split[split] += 1
        originals = {x["orig"] for x in rows}
        raw_split[split] += len(originals)
        records_split[split] += len(rows)
        boxes_split[split] += sum(
            {x["orig"]: len(x["det"]["boxes"]) for x in rows}.values()
        )
        flags = []
        if len(splits) > 1:
            flags.append("cross_split")
        if len({x["species_name"] for x in linked}) > 1:
            flags.append("species_conflict")
        if any(x["species_name"] in {"甲鱼", "其他淡水鱼"} for x in rows):
            flags.append("species_scope")
        if any(len(x["det"]["boxes"]) != 1 for x in rows):
            flags.append("ambiguous_instance")
        uncut = [x for x in rows if "touches" not in x["quality_reason"]]
        if not uncut:
            flags.append("all_touch")
        candidates = [x for x in uncut if traceable(x)]
        if not candidates:
            flags.append("no_traceable_uncut")
        representative = min(candidates or uncut or rows, key=lambda x: x["sha"])[
            "orig"
        ]
        for orig in sorted(originals):
            local = [x for x in rows if x["orig"] == orig]
            reasons = flags.copy()
            if orig != representative:
                reasons.append("same_component")
            reason = reasons[0] if reasons else "historical_candidate"
            if not reasons:
                retained[split] += 1
            if not any(traceable(x) for x in local):
                reasons.append("no_trace")
            if any("touches" in x["quality_reason"] for x in local):
                reasons.append("touch")
            reasons.extend(
                [
                    "rights_unknown",
                    "current_eligibility_unknown",
                    "exposure_unknown",
                    "near_duplicate_unverified",
                    "obstruction_unverified",
                    "decode_not_run",
                ]
            )
            if "test" in splits:
                reasons.append("test_protected")
            if "val" in splits:
                reasons.append("validation_protected")
            overlap.update(set(reasons))
            primary[reason] += 1
            ledger.append(
                {
                    "source": local[0]["sha"],
                    "species": local[0]["species_key"],
                    "review_ids": sorted(x["source_review_id"] for x in local),
                    "group": digest(group.encode()),
                    "historical_split": split,
                    "historical_primary": reason,
                    "all_reasons": reasons,
                    "strict": "quarantine",
                }
            )
    require(
        sum(primary.values()) == len({x["orig"] for x in target})
        and not retained["conflict"],
        "waterfall imbalance",
    )
    return {
        "primary": primary,
        "overlap": overlap,
        "retained": retained,
        "groups": groups_split,
        "originals": raw_split,
        "reviews": records_split,
        "instances": boxes_split,
        "strict_eligible": 0,
    }, ledger


def normalized(ledger, pool, cls):
    """One row per source for kit split_audit.py. No evidence defaults to approved."""
    classification = defaultdict(set)
    for x in cls:
        classification[x["orig"]].add(x["split"])
    mapping = {x["sha"]: x for x in pool}
    result = []
    for row in ledger:
        x = mapping[row["source"]]
        splits = classification[x["orig"]]
        cls_split = (
            next(iter(splits))
            if len(splits) == 1
            else ("absent_verified" if not splits else "unknown")
        )
        result.append(
            {
                "source": row["source"],
                "species": row["species"],
                "links": ["component/" + row["group"]],
                "det": x["det"]["split"],
                "cls": cls_split,
                "eligible": None,
                "scope": "unknown",
                "protected": True if "test_protected" in row["all_reasons"] else None,
                "exposed": None,
                "group_verified": None,
                "visual_checked": None,
                "usable": None,
                "species_verified": None,
            }
        )
    return result


def pilot(ledger, seed):
    """Metadata-only planning. No photo opens, assignments or grant of scope."""
    keep = [
        r
        for r in ledger
        if r["historical_primary"] == "historical_candidate"
        and r["historical_split"] in ("train", "val")
    ]
    keep.sort(key=lambda r: digest((seed + r["source"]).encode()))
    train = [r for r in keep if r["historical_split"] == "train"]
    first = [r for r in train if r["species"] == MANDARIN][:8] + [
        r for r in train if r["species"] != MANDARIN
    ][:12]
    extra = [r for r in train if r not in first][: 48 - len(first)]
    val = [r for r in keep if r["historical_split"] == "val"][:12]
    require(
        len({r["group"] for r in first + extra + val}) == len(first + extra + val),
        "duplicate planning group",
    )
    return {
        "double_review_development": first,
        "additional_development": extra,
        "validation_sequestered": val,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot", type=Path)
    p.add_argument("baseline", type=Path)
    p.add_argument(
        "--ledger",
        action="store_true",
        help="write a private per-content ledger next to private input",
    )
    p.add_argument(
        "--live-registry",
        action="store_true",
        help="explicitly check read-only PostgreSQL projection",
    )
    args = p.parse_args()
    path = args.snapshot.resolve()
    require(
        not path.is_relative_to(Path(__file__).resolve().parents[2])
        and not path.stat().st_mode & 0o077,
        "snapshot must be private and outside the repository",
    )
    pool, cls, summary = historical_audit(path, load(args.baseline))
    if args.live_registry:
        from audit_registry import reconcile, registry_projection

        moment, live = registry_projection(pool)
        counts, _ = reconcile(pool, live)
        summary["live_registry"] = {"sampled": moment, "projected_fields_only": counts}
    groups = group_history(pool, cls, load(path / "sources.json"))
    for kind, rows in [
        ("all", pool),
        ("mandarin", [r for r in pool if r["species_key"] == MANDARIN]),
    ]:
        summary[kind], ledger = waterfall(rows, groups)
        if kind == "all":
            plan = pilot(ledger, load(args.baseline)["accepted"])
            summary["capacity_only"] = {k: len(v) for k, v in plan.items()}
            if args.ledger:
                with (path / "private_normalized.json").open("x") as out:
                    json.dump(normalized(ledger, pool, cls), out)
                with (path / "private_historical_shortlist.json").open("x") as out:
                    json.dump(plan, out)
        if args.ledger:
            with (path / ("private_" + kind + ".jsonl")).open("x") as out:
                for item in ledger:
                    print(json.dumps(item), file=out)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    os.umask(0o077)
    main()
