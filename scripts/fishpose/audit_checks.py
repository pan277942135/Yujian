"""No-media D0.1 admission simulation and synthetic regression tests.

Checks do not authorize reading pictures, create assignments or issue grants.
"""

import unittest
from collections import Counter, defaultdict

if __package__:
    from .audit import Components, checked_box, pilot, waterfall
    from .audit_fetch import data_allowed
    from .audit_registry import reconcile
else:
    from audit import Components, checked_box, pilot, waterfall
    from audit_fetch import data_allowed
    from audit_registry import reconcile


def audit_groups(ledger, evidence):
    """Join private evidence, propagating unresolved states through linked aliases."""
    graph = Components()
    for row in ledger:
        key = row["source"]
        graph.connect(key, [("group", row["group"])])
        proof = evidence.get(key, {})
        for kind in ("event", "frames", "aliases", "reviewed_near", "upright_pixels"):
            graph.connect(
                key,
                [
                    (kind, link)
                    for link in proof.get(kind, [])
                    if isinstance(link, str) and link.strip()
                ],
            )
    groups = defaultdict(list)
    for row in ledger:
        groups[graph.find(row["source"])].append(row)
    counts = Counter()
    for rows in groups.values():
        issues = set()
        splits = {r["historical_split"] for r in rows}
        if len(splits) > 1 or not splits.issubset({"train", "val", "test"}):
            issues.add("mixed_or_missing_split")
        if "test" in splits:
            issues.add("test")
        for r in rows:
            proof = evidence.get(r["source"], {})
            if proof.get("scope") != "approved":
                issues.add("scope_unknown_or_denied")
            for field in ("exposed", "withdrawn", "protected"):
                if proof.get(field) is not False:
                    issues.add(field + "_or_unknown")
            for field in (
                "eligible",
                "approved",
                "live_match",
                "decoded",
                "usable",
                "verified_group",
                "near_reviewed",
                "scene_verified",
                "species_verified",
            ):
                if proof.get(field) is not True:
                    issues.add(field + "_unverified")
            if r["historical_primary"] not in {
                "historical_candidate",
                "same_component",
            }:
                issues.add("historical_filter")
        if not any(r["historical_primary"] == "historical_candidate" for r in rows):
            issues.add("no_representative")
        if issues:
            counts["quarantined"] += 1
            counts.update(issues)
        else:
            counts[next(iter(splits))] += 1
    return dict(counts)


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.ledger = [
            {
                "source": k,
                "group": k,
                "historical_split": "train",
                "historical_primary": "historical_candidate",
                "species": "fish",
            }
            for k in "abc"
        ]
        self.evidence = {
            k: {
                "scope": "approved",
                "withdrawn": False,
                "protected": False,
                "exposed": False,
                "eligible": True,
                "approved": True,
                "live_match": True,
                "decoded": True,
                "usable": True,
                "verified_group": True,
                "near_reviewed": True,
                "scene_verified": True,
                "species_verified": True,
            }
            for k in "abc"
        }

    def test_scope_and_unknown(self):
        self.assertEqual(audit_groups(self.ledger, {})["quarantined"], 3)
        self.assertEqual(audit_groups(self.ledger, self.evidence)["train"], 3)
        self.evidence["a"]["withdrawn"] = True
        self.evidence["b"]["scope"] = "display"
        self.evidence["c"].pop("exposed")
        self.assertEqual(audit_groups(self.ledger, self.evidence)["quarantined"], 3)

    def test_transitive_reviewed_near_and_frame(self):
        self.evidence["a"]["frames"] = ["event-a"]
        self.evidence["b"].update(frames=["event-a"], reviewed_near=["near"])
        self.evidence["c"]["reviewed_near"] = ["near"]
        self.assertEqual(audit_groups(self.ledger, self.evidence), {"train": 1})
        self.ledger[-1]["historical_split"] = "val"
        self.assertEqual(
            audit_groups(self.ledger, self.evidence)["mixed_or_missing_split"], 1
        )
        self.ledger[-1]["historical_split"] = "test"
        self.assertNotIn("train", audit_groups(self.ledger, self.evidence))

    def test_pilot_quarantines_test(self):
        self.ledger[0]["historical_split"] = "test"
        self.ledger[1]["historical_split"] = "val"
        self.ledger[2]["historical_split"] = "conflict"
        plan = pilot(self.ledger, "synthetic")
        self.assertEqual(list(map(len, plan.values())), [0, 0, 1])

    def test_no_media_access(self):
        for name in [
            "raw/batches/a/images/main.png",
            "datasets/accepted_pool/images/a.jpg",
            "detector-datasets/DET_DS_v0.3/archive.tar.gz",
        ]:
            self.assertFalse(data_allowed(name))
        self.assertTrue(data_allowed("datasets/accepted_pool/manifest.csv"))

    def test_box(self):
        self.assertTrue(checked_box([0, 0.1, 1, 0.9]))
        for box in ([False, 0, 1, 1], [0, 0, 0.1, float("nan")], [0, 0.9, 0.9, 0.2]):
            self.assertFalse(checked_box(box))

    def test_immutable_waterfall(self):
        a = {
            "group": "same",
            "split": "train",
            "orig": "1",
            "sha": "a",
            "species_key": "fish",
            "species_name": "鱼",
            "source_review_id": "1",
            "quality_reason": "",
            "det": {"split": "val", "boxes": [{}]},
            "link": {},
        }
        b = {**a, "orig": "2", "sha": "b", "source_review_id": "2"}
        totals, ledger = waterfall([a, b], {"same": [a, b]})
        self.assertEqual(totals["primary"], {"cross_split": 2})
        self.assertTrue(all(r["strict"] == "quarantine" for r in ledger))

    def test_registry_recheck(self):
        pool = [
            {
                "source_review_id": "1",
                "image_id": "i",
                "batch_id": "b",
                "species_name": "鱼",
                "species_key": "fish",
                "accepted_bbox": "[0,0,1,1]",
            }
        ]
        record = {
            "review_id": 1,
            "image_asset_id": 1,
            "crop_asset_id": 1,
            "batch_id": "b",
            "image_id": "i",
            "crop_image": "i",
            "crop_batch": "b",
            "review_status": "approved",
            "truth_species": "鱼",
            "species_name": "鱼",
            "species_key": "fish",
            "duplicate_of_image_asset_id": None,
            "training_eligible": True,
            "crop_status": "ACCEPTED",
            "accepted_bbox_json": "[0,0,1,1]",
        }
        for changes, result in [
            ({}, "live_fields_match"),
            ({"training_eligible": False}, "ineligible"),
            ({"crop_image": "other"}, "join_mismatch"),
            ({"accepted_bbox_json": None}, "bbox_drift"),
            ({"truth_species": "另一种"}, "species_conflict"),
        ]:
            self.assertEqual(reconcile(pool, [{**record, **changes}])[0][result], 1)


if __name__ == "__main__":
    unittest.main()
