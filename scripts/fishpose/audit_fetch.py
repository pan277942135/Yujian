"""Create a private frozen metadata snapshot with GCS list + generation-pinned GET.

No registry startup, CDN requests, media downloads, image previews or write APIs.
Use an existing read-only ADC identity authorized for these specific manifests.
"""

import argparse
import base64
import csv
import hashlib
import io
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PREFIXES = (
    "raw/batches/",
    "datasets/accepted_pool/",
    "datasets/DS_M1_v1.1/",
    "detector-datasets/DET_DS_v0.3/",
    "operator-audits/historical_exact_duplicate_cleanup_v1/",
)
FIXED = {
    "pool.csv": PREFIXES[1] + "manifest.csv",
    "metadata.json": PREFIXES[1] + "metadata.json",
    **{
        key: PREFIXES[2] + key
        for key in (
            "manifest.csv",
            "manifest_all.csv",
            "training_manifest.csv",
            "freeze_report.json",
        )
    },
    **{
        key: PREFIXES[3] + key
        for key in ("bootstrap_manifest.json", "bootstrap_report.json")
    },
}
AUDITS = ("cleanup_plan.json", "execution_metadata.json")
SOURCE_FILES = ("/metadata/fish_manifest.csv", "/source_list.csv", "/manifest.csv")
VISIBLE = {"image_id", "file_name", "batch_id", "sha256"}
HASHED = {
    "image_path",
    "filename",
    "md5",
    "hash_md5",
    "source_url",
    "image_url",
    "tid",
    "phash",
    "group_id",
    "note_id",
    "angle",
    "scene",
    "license_status",
}


def data_allowed(name):
    return (
        name in FIXED.values()
        or (name.startswith(PREFIXES[0]) and name.endswith(SOURCE_FILES))
        or (name.startswith(PREFIXES[4]) and name.split("/")[-1] in AUDITS)
    )


def source_index(blob):
    result = []
    for row in csv.DictReader(io.StringIO(blob.decode("utf-8-sig"))):
        clean = {k: v for k, v in row.items() if k in VISIBLE and isinstance(v, str)}
        for key in HASHED:
            value = (row.get(key) or "").strip()
            if value:
                clean[key] = hashlib.sha256(value.encode()).hexdigest()
        result.append(clean)
    return result


def snapshot(bucket, path):
    path = path.resolve()
    if path.is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("Snapshot must be outside the repository")
    path.mkdir(mode=0o700, exist_ok=False)

    def scan(prefix):
        return [
            {
                "name": b.name,
                "generation": str(b.generation),
                "size": str(b.size),
                "updated": b.updated.isoformat(),
                "md5Hash": b.md5_hash,
            }
            for b in bucket.list_blobs(
                prefix=prefix,
                fields="nextPageToken,items(name,generation,size,md5Hash,updated)",
            )
        ]

    with ThreadPoolExecutor(max_workers=4) as pool:
        objects = {
            item["name"]: item for items in pool.map(scan, PREFIXES) for item in items
        }

        def download(name):
            if not data_allowed(name):
                raise ValueError("Metadata outside allowlist")
            meta = objects[name]
            generation = int(meta["generation"])
            data = bucket.blob(name, generation=generation).download_as_bytes(
                if_generation_match=generation, timeout=60
            )
            actual = base64.b64encode(
                hashlib.md5(data, usedforsecurity=False).digest()
            ).decode()
            if meta["md5Hash"] != actual:
                raise ValueError("Metadata integrity mismatch")
            return data

        for filename, remote in FIXED.items():
            (path / filename).write_bytes(download(remote))
        for filename in AUDITS:
            remote = max(
                (
                    x
                    for x in objects
                    if x.startswith(PREFIXES[4]) and x.endswith("/" + filename)
                ),
                key=lambda x: objects[x]["updated"],
            )
            (path / filename).write_bytes(download(remote))
        batches = set()
        for filename in ["pool.csv", "manifest.csv"]:
            with (path / filename).open(encoding="utf-8-sig", newline="") as f:
                batches.update(row["source_batch"] for row in csv.DictReader(f))
        names = [
            name
            for name in objects
            if name.startswith(PREFIXES[0])
            and name.split("/")[2] in batches
            and data_allowed(name)
        ]

        def read_source(name):
            return name, source_index(download(name))

        sources = dict(pool.map(read_source, names))
        (path / "sources.json").write_text(json.dumps(sources))
        (path / "obj.json").write_text(json.dumps(list(objects.values())))
    print("Read-only metadata snapshot complete", len(sources), "source indexes")


if __name__ == "__main__":
    import google.auth
    from google.cloud import storage

    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    credentials, project = google.auth.default(
        scopes=["https://www.googleapis.com/auth/devstorage.read_only"]
    )
    client = storage.Client(credentials=credentials, project=project)
    snapshot(client.bucket(os.environ["FISHPOSE_AUDIT_BUCKET"]), args.destination)
