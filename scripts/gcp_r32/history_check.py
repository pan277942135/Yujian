"""Read metadata for the frozen historical references. Persist fingerprints only."""

import hashlib, json, re, urllib.request, urllib.error, urllib.parse
from concurrent.futures import ThreadPoolExecutor


def inventory(path, bucket, token):
    if not path.exists():
        return {}
    data = json.loads(path.read_text())
    keys = set(data["pending"]) | set(data["found"])
    if len(keys) != 45 or not all(
        re.fullmatch(r"fish-assets/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+/?", k)
        and not {".", ".."}.intersection(k.split("/"))
        for k in keys
    ):
        return {}

    def check(k):
        link = (
            "https://storage.googleapis.com/storage/v1/b/"
            + bucket
            + "/o/"
            + urllib.parse.quote(k, safe="")
            + "?fields=generation"
        )
        try:
            with urllib.request.urlopen(
                urllib.request.Request(
                    link, headers={"Authorization": "Bearer " + token}
                ),
                timeout=8,
            ) as res:
                status = res.status
        except urllib.error.HTTPError as e:
            status = e.code
        except OSError:
            status = 0
        return hashlib.sha256(k.encode()).hexdigest(), [
            len(data["pending"].get(k, [])),
            status,
        ]

    with ThreadPoolExecutor(5) as pool:
        return dict(pool.map(check, sorted(keys)))


if __name__ == "__main__":
    from collections import Counter
    from pathlib import Path
    from preview import cli

    p = "project-9ed80efd-dc7c-4960-b6b"
    root = Path.home() / "yujian-backend/evidence"
    refs = inventory(
        root / "gcp-r3" / p / "fish-assets-review.json",
        p + "-r3-media",
        cli("auth", "print-access-token"),
    )
    print(Counter(r[1] for r in refs.values()))
