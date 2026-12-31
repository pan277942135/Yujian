"""Keep the frozen GCS denominator distinct from the stricter HTTP matrix."""

import json, sys
from pathlib import Path
from collections import Counter
import importlib.util

spec = importlib.util.spec_from_file_location(
    "r33_check", Path(__file__).resolve().parents[2] / "docs/backend/gcp-r33/check.py"
)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
compare, index = check.compare, check.index


def reconcile(snapshot, latest):
    def matrix(data):
        rows = []
        for row in data["rows"]:
            item = dict(row)
            if row.get("decoded") and row.get("generation"):
                item["state"] = "ok"
            rows.append(item)
        return rows

    a, b = matrix(snapshot), matrix(latest)
    before, after = index(a), index(b)
    delta = compare(a, b)
    delta["binding_changes"] = [
        k
        for k in before
        if any(
            before[k].get(f) != after[k].get(f) for f in ("generation", "fingerprint")
        )
    ]
    delta["media"] = Counter(x["state"] for x in latest["rows"])
    delta["media_404"] = sum(x.get("http") == 404 for x in latest["rows"])
    return delta


if __name__ == "__main__":
    first, now = map(Path, sys.argv[1:])
    print(
        json.dumps(
            reconcile(json.loads(first.read_text()), json.loads(now.read_text()))
        )
    )
