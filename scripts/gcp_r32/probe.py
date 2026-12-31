import requests

url = "http://127.0.0.1:8322/admin/"
assert (
    requests.get(
        url,
        headers={
            "X-Goog-Authenticated-User-Email": "demo",
            "Authorization": "Bearer mobile",
        },
    ).status_code
    == 403
)
s = requests.Session()
s.headers["x-fixture"] = "yes"
for p in [
    "me",
    "health",
    "overview",
    "users",
    "users/1",
    "catches",
    "catches/1",
    "species",
    "species/carp",
    "gaps",
    "users?cursor=20",
]:
    r = s.get(url + "api/v1/" + p)
    assert r.ok and "no-store" in r.headers["Cache-Control"], (p, r.status_code)
for p, status in [("users?limit=101", 422), ("catches/2", 404), ("media/catch/1", 403)]:
    assert s.get(url + "api/v1/" + p).status_code == status
assert s.post(url + "write/v1/assets").status_code == 404
assert s.post(url + "logout", headers={"X-R32-Action": "logout"}).status_code == 204
print("reader HTTP checks passed")
