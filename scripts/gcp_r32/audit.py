"""Owner-authenticated read-only acceptance probes. Do not output records or object names."""

import concurrent.futures, json, os, time, urllib.error, urllib.request
from pathlib import Path
from preview import cli

url = cli(
    "run",
    "services",
    "describe",
    "yujian-r32-admin",
    "--region=asia-east1",
    "--format=value(status.url)",
)
assert url.startswith("https://yujian-r32-admin-") and url.endswith(".run.app")
token = cli("auth", "print-identity-token")
out = Path(os.environ["OUT"])


def request(path, method="GET", auth=True):
    headers = (
        {"Authorization": "Bearer " + token, "X-R32-Identity": token}
        if auth
        else {"Authorization": "Bearer invalid-mobile"}
    )
    req = urllib.request.Request(url + "/admin/" + path, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=70) as res:
            assert res.status == 200 and "no-store" in res.headers["Cache-Control"]
            if res.headers.get_content_type() == "image/jpeg":
                assert res.read(2) == bytes([255, 216])
                return 200
            return json.load(res)
    except urllib.error.HTTPError as e:
        return e.code


def api(path):
    return request("api/v1/" + path)


assert request("api/v1/users", auth=False) in (401, 403)
assert request("write/v1/assets", "POST") in (403, 404, 405)
assert api("users?limit=101") == 422
assert api("media/other/123") == 404
assert api("media/asset/not-an-id") == 404
revision = api("me")["revision"]
totals = api("overview")
summary = {"revision": revision, "totals": totals}
for name in ["users", "catches", "species", "gaps"]:
    rows = []
    cursor = 0
    while cursor is not None:
        page = api(f"{name}?cursor={cursor}&limit=20")
        assert isinstance(page, dict) and len(page["items"]) <= 20
        rows += page["items"]
        cursor = page["next"]
        assert len(rows) < 5000
    if name != "gaps":
        assert len(set(r["id"] for r in rows)) == len(rows) == totals[name]
    if name == "users":
        assert all(
            set(r) == set("id nickname disabled created_at avatar catches".split())
            and r["nickname"].endswith("••")
            for r in rows
        )
        assert not api("users?q=R32-00000000-NOMATCH")["items"]
        users = {r["id"]: r["catches"] for r in rows}
    if name == "catches":
        assert sum(users.values()) == len(rows) and all(
            r["user_id"] in users for r in rows
        )
        item = rows[0]
        assert all(
            r["user_id"] == item["user_id"] and r["species_id"] == item["species_id"]
            for r in api(
                "catches?user_id="
                + item["user_id"]
                + "&species_id="
                + item["species_id"]
            )["items"]
        )
    if name == "species":
        assert sum(r["active_slots"] for r in rows) == totals["active_slots"]
        record = api("species/" + max(rows, key=lambda r: r["active_slots"])["id"])
        assert len(record["slots"]) == 6
        active = [v for v in record["slots"].values() if v]
        if active:
            summary["asset"] = api("media/asset/" + str(active[0]))
    if name == "gaps":
        from collections import Counter

        summary["categories"] = dict(Counter(r["state"] for r in rows))
        summary["history"] = sum(bool(r["historical"]) for r in rows)
        summary["live_history"] = sum(
            bool(r["historical"] and r["active"]) for r in rows
        )
        (out / "object-status.json").write_text(json.dumps(rows))
    print(name, len(rows), flush=True)


def timed(n):
    begin = time.monotonic()
    assert api("health")["ready"]
    return round(time.monotonic() - begin, 3)


with concurrent.futures.ThreadPoolExecutor(4) as pool:
    summary["seconds"] = sorted(pool.map(timed, range(8)))
print(summary)
(out / "audit.json").write_text(json.dumps(summary))
