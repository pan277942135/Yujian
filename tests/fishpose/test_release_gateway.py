import base64
import gzip
import hashlib
import json

import unittest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from scripts.fishpose.review_gateway import ReviewGateway, validate_host
from scripts.fishpose.import_review_assets import BLOBS, verify_manifest, read_blob

HOST = "review.example.org"
ORIGIN = "https://" + HOST
HEADERS = {"x-forwarded-proto": "https", "origin": ORIGIN}


def client(peer="127.0.0.1"):
    app = FastAPI()

    @app.api_route("/login", methods=["GET", "POST"])
    async def check(request: Request):
        return str(request.base_url)

    async def remote(scope, receive, send):
        await ReviewGateway(app, HOST)(dict(scope, client=(peer, 1234)), receive, send)

    return TestClient(remote, base_url="http://" + HOST)


class ReleaseTests(unittest.TestCase):
    def test_no_host_patterns(self):
        for host in ("", "*", "a.b:443", "localhost", "a..com", "127.0.0.1",
                     "a.com/path", "foo@a.com", "a.com\n"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                validate_host(host)

    def test_login_pins_public_origin(self):
        c = client()
        r = c.post("/login", headers={**HEADERS, "x-forwarded-host": "external.test"})
        assert r.status_code == 200 and r.json() == ORIGIN + "/"
        assert "no-store" in r.headers["cache-control"]
        assert c.get("/login", headers={"x-forwarded-proto": "https"}).status_code == 200
        assert client("192.0.2.2").post("/login", headers=HEADERS).status_code == 403


    def test_login_form_keeps_origin_private_and_rejects_null(self):
        c = client()
        page = c.get("/login", headers={"x-forwarded-proto": "https"})
        # Chromium sends Origin: null on form POST with no-referrer.
        assert page.headers["referrer-policy"] == "same-origin"
        assert c.post("/login", headers={**HEADERS, "origin": "null"}).status_code == 403

    def test_denied(self):
        c = client()
        for headers in [{}, {"x-forwarded-proto": "https"},
                        {**HEADERS, "origin": "https://other.test"},
                        {**HEADERS, "host": "other.test"},
                        {**HEADERS, "x-forwarded-proto": "http"},
                        list(HEADERS.items()) + [("origin", ORIGIN)]]:
            with self.subTest(headers=headers):
                self.assertEqual(c.post("/login", headers=headers).status_code, 403)


    def test_manifest_pin_and_approval(self):
        spec = {"licensed": True, "runtime": "@mediapipe/tasks-vision@1.5.0",
                "sha256": {n: h for n, _, h in BLOBS.values() if n}}
        raw = json.dumps(spec).encode()
        pin = hashlib.sha256(raw).hexdigest()
        verify_manifest(raw, pin)
        with self.assertRaises(ValueError):
            verify_manifest(raw, "0" * 64)
        for change in ({"licensed": False}, {"runtime": "other"}, {"sha256": dict.fromkeys(spec["sha256"], "0" * 64)}):
            bad = json.dumps({**spec, **change}).encode()
            with self.assertRaises(ValueError):
                verify_manifest(bad, hashlib.sha256(bad).hexdigest())


    def test_bounded_import(self):
        page = b'<script id="asset-mpjs">' + base64.b64encode(gzip.compress(b"unit")) + b"</script>"
        assert read_blob(page, "mpjs", 4) == b"unit"
        for data, size in [(page, 3), (page + page, 4), (b"", 4)]:
            with self.assertRaises(ValueError):
                read_blob(data, "mpjs", size)
