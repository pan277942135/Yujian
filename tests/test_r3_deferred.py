"""Regression for the December R3 inventory. Synthetic keys only."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from scripts.gcp_r3 import deferred as d


class Gaps(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.rows = {f"fish-assets/{i}": [1, 2, "crc"] for i in range(299)}
        self.keys = {f"fish-assets/x/{i}" for i in range(45)}
        self.refs = self.keys.union(self.rows)
        self.cache = dict(sha256="sha", summary=dict(refs=sorted(self.refs)))
        self.save(self.folder / "manifest.json", self.rows)
        self.history = self.folder / "history.jsonl"
        self.history.write_text(json.dumps(["fish_knowledge_asset_versions",
            dict(id=1, object_name="fish-assets/x/0", secret="omit")]))

    def save(self, path, obj):
        path.write_text(json.dumps(obj))

    def baseline(self):
        return d.baseline(self.folder, d.SOURCE, self.cache, "sha", self.save)

    def test_pinned(self):
        self.assertEqual(self.baseline(), self.keys)
        self.save(self.folder / "manifest.json", {})
        self.assertEqual(self.baseline(), self.keys)
        self.assertFalse(d.baseline(self.folder, [], self.cache, "sha", self.save))
        with self.assertRaises(ValueError):
            d.baseline(self.folder, d.SOURCE, self.cache, "other", self.save)

    def test_missing_evidence(self):
        (self.folder / "manifest.json").unlink()
        self.assertFalse(self.baseline())

    def test_user_media_not_eligible(self):
        for prefix in ("user_avatars", "user_catches", "fish-bside", "bside-assets"):
            self.cache["summary"]["refs"] = list(self.refs - {"fish-assets/x/0"}) + [prefix+"/1"]
            self.assertFalse(self.baseline())

    def test_audit_and_recovery(self):
        allowed = self.baseline()
        self.rows["fish-assets/x/1"] = [1, 2, "crc"]
        totals = {"fish-assets": dict(missing=44)}
        doc = d.reconcile(self.refs, self.rows, totals, allowed, self.history)
        self.assertEqual(doc["found"], ["fish-assets/x/1"])
        self.assertEqual(doc["pending"]["fish-assets/x/0"][0]["id"], 1)
        self.assertNotIn("omit", str(doc))
        d.validate(totals, doc["pending"])

    def test_swap(self):
        allowed = self.baseline()
        self.rows["fish-assets/x/1"] = self.rows.pop("fish-assets/1")
        totals = {"fish-assets": dict(missing=45)}
        doc = d.reconcile(self.refs, self.rows, totals, allowed, self.history)
        self.assertEqual(doc["blocking"], ["fish-assets/1"])
        with self.assertRaises(ValueError):
            d.validate(totals, doc["pending"])

    def test_transfer(self):
        from scripts.gcp_r3 import objects

        blob = SimpleNamespace(generation=1, size=2, crc32c="crc")
        src = SimpleNamespace(get_blob=lambda key: blob)
        dst = SimpleNamespace(get_blob=lambda key: blob)
        totals = {"fish-assets": dict(missing=45, deferred=45, skipped=0, conflict=0)}
        pending = self.baseline()
        with self.assertRaises(ValueError):
            objects.transfer(src, dst, self.rows, totals, self.folder)
        result = objects.transfer(src, dst, self.rows, totals, self.folder, pending)
        self.assertEqual(result, self.rows)
        src.get_blob = lambda key: None
        with self.assertRaises(ValueError):
            objects.transfer(src, dst, self.rows, totals, self.folder, pending)
