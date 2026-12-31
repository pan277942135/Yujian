"""One historical fish-assets exception. Object keys stay in local private evidence."""

import json
from pathlib import Path

SOURCE = [1791896272727135, 16929337, "XLtVMw=="]
PREFIX = "fish-assets/"


def eligible(keys):
    return len(keys) == 45 and all(
        k.startswith(PREFIX) and k != PREFIX and ".." not in k.split("/")
        for k in keys
    )


def baseline(folder: Path, pin, cache, backup_sha, save):
    """Freeze the original difference before replacing either cache or manifest."""
    if pin != SOURCE:
        return set()
    locked = folder / "fish-assets-baseline.json"
    if locked.exists():
        prior = json.loads(locked.read_text())
        keys = set(prior["keys"])
        if prior["backup_sha"] != backup_sha or not eligible(keys):
            raise ValueError("invalid historical exception")
        return keys
    path = folder / "manifest.json"
    if not path.exists() or cache.get("sha256") != backup_sha:
        return set()
    rows = json.loads(path.read_text())
    refs = set(cache["summary"]["refs"])
    keys = refs.difference(rows)
    if len(rows) != 299 or not set(rows) <= refs or not eligible(keys):
        return set()
    save(locked, dict(backup_sha=backup_sha, keys=sorted(keys)))
    return keys


def reconcile(refs, manifest, totals, allowed, history):
    missing = set(refs).difference(manifest)
    pending = missing & allowed
    if pending and not eligible(allowed):
        raise ValueError("invalid exception scope")
    if pending:
        totals["fish-assets"]["deferred"] = len(pending)
    # Match references to their original rows without copying personal fields.
    index = {key: [] for key in sorted(pending)}
    if index:
        with history.open() as stream:
            for line in stream:
                table, row = json.loads(line)
                if table == "summary" or not table.startswith("fish"):
                    continue
                for field, raw in row.items():
                    if not isinstance(raw, str):
                        continue
                    key = raw
                    if raw.startswith("gs://"):
                        key = raw.split("/", 3)[-1]
                    elif raw.startswith("/api/v1/fish/knowledge-media/"):
                        species, kind, name = raw.split("/")[-3:]
                        sub = "cover" if kind == "cover" else "cards"
                        key = f"fish-assets/{species}/{sub}/{name}"
                        version = f"fish-assets/fish-knowledge/{species}/{kind}/{name}"
                        if version in index:
                            key = version
                    if key in index:
                        index[key].append(dict(table=table, field=field,
                            **{k: row[k] for k in ("id", "species_id", "card_type", "status")
                               if k in row}))
    return dict(pending=index, blocking=sorted(missing - pending),
                found=sorted(allowed.intersection(manifest)))


def validate(totals, pending):
    if len(pending) > 45 or any(not k.startswith(PREFIX) for k in pending):
        raise ValueError("invalid deferred assets")
    for prefix, counts in totals.items():
        expected = len(pending) if prefix == "fish-assets" else 0
        if counts["missing"] != expected or counts.get("deferred", 0) != expected:
            raise ValueError("unapproved missing objects")
    if pending and "fish-assets" not in totals:
        raise ValueError("missing inventory")
