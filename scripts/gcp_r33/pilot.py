"""Operator-only one-slot proof. Never shipped in either service."""

import sys, io, time, json, uuid, os
from pathlib import Path
from PIL import Image, ImageDraw
from urllib.request import Request, urlopen
from google.oauth2.credentials import Credentials
from google.cloud import storage
from google.cloud.sql.connector import Connector, IPTypes
from sqlalchemy import create_engine, text
from core import Slot, execute, sha, fingerprint, image

os.umask(0o077)
p = "project-9ed80efd-dc7c-4960-b6b"
d = json.load(sys.stdin)
creds = Credentials(d["access"])
bucket = storage.Client(project=p, credentials=creds).bucket(p + "-r3-media")
origin = "https://yujian-r31-mobile-g5jwioga4q-de.a.run.app"
sid, role = "grass_carp", "GEAR"
slot = dict(species_id=sid, role=role)
source = "4fe2e1c597d07bdffc1b0b234e6c633c71687afa039d1ac6d48dbc17d0d22e2a"
evidence = Path("/out/pilot.json")


def get(path):
    assert path.startswith("/api/v1/fish/") and ".." not in path
    with urlopen(
        Request(origin + path, headers={"Authorization": "Bearer " + d["identity"]}),
        timeout=25,
    ) as r:
        if "knowledge-media" in path:
            assert (
                r.headers.get_content_type() == "image/webp"
                and "no-store" in r.headers.get("Cache-Control", "")
            )
            data = r.read(10485761)
            image(data)
            return data
        return json.load(r)


def read():
    detail = get("/api/v1/fish/species/grass_carp/detail")
    asset = detail["knowledge_assets"][role]
    card = next(
        c for c in detail["cards"] if c["type"] == role or c["card_type"] == role
    )
    assert (
        asset["image_url"] == card["image_url"]
        and asset["version_id"] == card["asset_version_id"]
    )
    data = get(asset["image_url"])
    return (
        dict(
            url=asset["image_url"],
            version=asset["version_id"],
            sha=sha(data),
            copy=fingerprint(
                [card[k] for k in ["title", "description", "content", "sort_order"]]
            ),
            others=fingerprint(
                [a for k, a in sorted(detail["knowledge_assets"].items()) if k != role]
            ),
        ),
        data,
    )


def record():
    tmp = evidence.with_suffix(".tmp")
    tmp.write_text(json.dumps(state))
    tmp.replace(evidence)


def current():
    with db.begin() as c:
        return Slot(c, bucket, sid, role).current()


def change(action, expected, target="", raw=b""):
    body = dict(
        **slot,
        expected=expected,
        target=target,
        reason="授权单槽标记试点与恢复",
        mime="image/png",
        request_id=state[action]
    )
    assert action == "restore" or time.time() < state["expires"]
    return execute(db, bucket, "r33-pilot:" + str(state["expires"]), action, body, raw)


def restore():
    with db.begin() as c:
        item = c.execute(
            text(
                "select payload from r33.events where slot='grass_carp/GEAR' and id=:key"
            ),
            dict(key=state["publish"]),
        ).scalar()
    if not item:
        return
    event = json.loads(item)
    if current() == event["prior"]:
        return
    assert event["before"]["sha"] == source and current() == event["after"]
    result = change("restore", fingerprint(event["after"]), event["id"])
    assert result["state"] == "ACTIVE"
    state["restored"] = read()[0]
    record()
    assert state["restored"] == state["original"]
    print("legacy restored via gateway", flush=True)


with Connector(credentials=creds, refresh_strategy="LAZY") as connector:
    db = create_engine(
        "postgresql+pg8000://",
        pool_size=1,
        max_overflow=0,
        hide_parameters=True,
        creator=lambda: connector.connect(
            p + ":asia-east1:yujian-r3",
            "pg8000",
            user="r33_writer",
            password=d["pw"],
            db="yujian_r3",
            ip_type=IPTypes.PRIVATE,
        ),
    )
    if evidence.exists():
        state = json.loads(evidence.read_text())
        if d["mode"] == "check":
            sys.exit(0)
        if state.get("restored"):
            sys.exit(0)
        restore()
        print("previous pilot reconciled")
    else:
        old = current()
        original, data = read()
        assert (
            original["sha"] == source
            and original["version"] is None
            and old["card"] == 14
        )
        with db.begin() as c:
            assert Slot(c, bucket, sid, role).snapshot(old)["sha"] == source
        print("preflight: legacy GEAR and approved source match", flush=True)
        if d["mode"] == "check":
            sys.exit(0)
        assert d["mode"] == "pilot"
        state = dict(
            original=original,
            expires=int(time.time()) + 300,
            **{k: str(uuid.uuid4()) for k in ("publish", "restore", "upload")}
        )
        record()
        im = Image.open(io.BytesIO(data)).convert("RGB")
        mark = ImageDraw.Draw(im)
        mark.rectangle(
            (im.width - 90, im.height - 40, im.width - 8, im.height - 8), fill="#154050"
        )
        mark.text((im.width - 78, im.height - 34), "R33 QA", fill="white", font_size=16)
        out = io.BytesIO()
        im.save(out, "PNG")
        draft = change("upload", fingerprint(old), raw=out.getvalue())
        assert current() == old and draft["state"] == "DRAFT" and draft["sha"] != source
        try:
            pub = change("publish", fingerprint(old), draft["id"])
            assert pub["state"] == "ACTIVE"
            for k in ("published", "refreshed"):
                new = read()[0]
                state[k] = new
                record()
                assert (
                    new["sha"] == draft["sha"]
                    and new["version"] == pub["version"]
                    and new["url"] == pub["url"]
                )
                assert (
                    new["copy"] == original["copy"]
                    and new["others"] == original["others"]
                )
                print(k, new["version"], new["sha"][:12], flush=True)
        finally:
            restore()
    db.dispose()
