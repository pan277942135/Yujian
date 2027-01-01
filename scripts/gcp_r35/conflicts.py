"""Reproducible redacted R015 handoff, no cloud requests or asset bytes."""

import csv
from pathlib import Path

source = Path("docs/reports/MAIN_CLOSURE_09/Slots.tsv")
with open("docs/backend/gcp-r35/slots.csv") as stream:
    candidates = {(r["species"], r["role"]): r for r in csv.DictReader(stream)}
with source.open() as stream:
    rows = [
        r for r in csv.DictReader(stream, delimiter="\t") if r["state"] == "CONFLICT"
    ]
assert len(rows) == 68 and len({(r["species"], r["role"]) for r in rows}) == 68
fields = [
    "species",
    "role",
    "card",
    "version_id",
    "source",
    "claims",
    "decoded",
    "http",
    "hash_match",
]
with open("docs/reports/ADMIN_R35/conflicts.tsv", "w") as out:
    writer = csv.writer(out, delimiter="\t", lineterminator="\n")
    writer.writerow(
        fields + ["candidate_sha256_prefix", "live_object_fingerprint", "next"]
    )
    for row in rows:
        candidate = candidates[row["species"], row["role"]]
        assert (
            candidate["r015_state"] == "CONFLICT" and candidate["card"] == row["card"]
        )
        writer.writerow(
            [row[k] for k in fields]
            + [
                candidate["original_sha256"][:12] or "UNKNOWN",
                "NOT_IN_R015",
                "核对真实对象指纹、声明版本与文案，禁止直接重绑定",
            ]
        )
