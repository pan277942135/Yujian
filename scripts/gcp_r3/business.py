"""Use the same assertions for local integration and authenticated private Cloud Run."""

import io
import secrets

from PIL import Image


def exercise(client):
    api = "/api/v1"

    def call(method, path, token=None, expected=200, **kwargs):
        headers = {"Authorization": "Bearer " + token} if token else {}
        result = client.request(method, api + path, headers=headers, **kwargs)
        if result.status_code != expected:
            raise RuntimeError(
                f"{method} {path.split('/')[1]} expected {expected}, received {result.status_code}"
            )
        if expected >= 400:
            assert "detail" in result.json()
            return
        if expected == 204 or "image/" in result.headers.get("content-type", ""):
            return result.content
        return result.json()

    def account():
        payload = dict(
            username="r3_" + secrets.token_hex(8), password=secrets.token_urlsafe(24)
        )
        call(
            "POST",
            "/auth/register",
            json={**payload, "nickname": "验收账号"},
            expected=201,
        )
        return payload

    def login(login_data):
        return call("POST", "/auth/login", json=login_data)["access_token"]

    login_data = account()
    token = login(login_data)
    other = login(account())
    call("GET", "/me", expected=401)
    call("GET", "/admin/fish/species", token, expected=404)
    call("POST", "/inference/example/review", token, expected=404)
    call(
        "POST",
        "/auth/change-password",
        token,
        json={"current_password": "wrong", "new_password": secrets.token_hex(10)},
        expected=403,
    )
    version = call("GET", "/me", token)["profile_version"]
    change = {"nickname": "重登验收", "profile_version": version}
    call("PATCH", "/me/profile", token, json=change)
    call("PATCH", "/me/profile", token, json=change, expected=409)
    image = io.BytesIO()
    exif = Image.Exif()
    exif[274] = 6
    exif[270] = "private"
    Image.new("RGB", (42, 32), "teal").save(image, "JPEG", exif=exif)
    photo = ("r3.jpg", image.getvalue(), "image/jpeg")
    call(
        "POST",
        "/me/avatar",
        token,
        files={"file": ("bad.jpg", b"invalid", "image/jpeg")},
        expected=400,
    )
    call("POST", "/me/avatar", token, files={"file": photo})
    call("GET", "/me/avatar/media", other, expected=404)
    for enabled in (True, False):
        data = dict(
            enabled=enabled,
            source="settings",
            consent_version="AI_MODEL_IMPROVEMENT_V1",
        )
        assert (
            call("PUT", "/me/privacy/ai-model-improvement", token, json=data)[
                "ai_model_improvement"
            ]["enabled"]
            is enabled
        )
    password = secrets.token_urlsafe(24)
    call(
        "POST",
        "/auth/change-password",
        token,
        json={"current_password": login_data["password"], "new_password": password},
    )
    call("GET", "/me", token, expected=401)
    call("POST", "/auth/login", json=login_data, expected=401)
    token = login(dict(login_data, password=password))
    assert call("GET", "/users/me", token)["nickname"] == "重登验收"
    assert not call("GET", "/me/privacy", token)["ai_model_improvement"]["enabled"]
    with Image.open(io.BytesIO(call("GET", "/me/avatar/media", token))) as clean:
        assert not clean.getexif() and clean.size == (32, 42)
    caps = call("GET", "/catches/capabilities", token)
    assert (
        caps["metadata_version"] >= 1
        and caps["idempotency_keys"]
        and caps["lookup_by_client_record_id"]
    )
    ids = []
    upload_paths = []
    for who, key, minute in [
        (token, "one", "15:59"),
        (token, "two", "16:00"),
        (other, "one", "15:59"),
    ]:
        uploaded = call("POST", "/catches/upload-image", who, files={"image": photo})
        upload_paths.append(uploaded["image_url"][len(api) :])
        payload = dict(
            image_upload_id=uploaded["image_upload_id"],
            client_record_id=key,
            captured_at="2026-01-01T" + minute + ":00Z",
            location="上海",
            story="验收",
            species_id="sharpbelly",
            species_name="白条",
            model_version="synthetic-contract",
            confidence=0,
        )
        replies = [
            call("POST", "/catches", who, json=payload)
            for _ in range(6 if not ids else 1)
        ]
        restored = call("GET", "/catches/by-client-record/" + key, who)
        assert all(x["saved"] and x["catch_id"] == restored["id"] for x in replies)
        assert (restored["location"], restored["story"]) == ("上海", "验收")
        assert call("GET", restored["image_url"][len(api) :], who) == photo[1]
        assert (
            call("GET", "/catches/" + restored["id"] + "/bside-status", who)["status"]
            == "NONE"
        )
        call("POST", "/catches", who, json=dict(payload, story="冲突"), expected=409)
        ids.append(restored["id"])
    assert len(set(ids)) == 3
    call("GET", "/catches/" + ids[0] + "/media", other, expected=404)
    assert call("GET", "/catches/statistics", token)["record_days"] == 2
    assert [
        call("GET", "/catches?limit=1&offset=" + str(i), token)[0]["id"]
        for i in range(2)
    ] == ids[1::-1]
    call("DELETE", "/catches/" + ids[0], token, expected=204)
    call("GET", upload_paths[0], token, expected=404)
    call("GET", "/catches/" + ids[0] + "/media", token, expected=404)
    call("GET", "/catches/by-client-record/one", token, expected=410)
    assert call("GET", "/catches/statistics", token)["record_days"] == 1
    assert len(call("GET", "/catches", token)) == 1
