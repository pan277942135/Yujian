"""Run inside the pinned reader image. Never persist service credentials."""

import sys, json, io, re, hashlib
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from collections import Counter

sys.path.insert(0, "/srv")
import reader as r
from google.oauth2.credentials import Credentials
from google.cloud.sql.connector import Connector, IPTypes
from google.cloud import storage
from sqlalchemy import create_engine, text
from PIL import Image

project = "project-9ed80efd-dc7c-4960-b6b"
inputs = json.load(sys.stdin)
credentials = Credentials(inputs["access"])
client = storage.Client(project=project, credentials=credentials)
bucket = client.bucket(project + "-r3-media")
origin = "https://yujian-r31-mobile-g5jwioga4q-de.a.run.app"


def get(path):
    assert path.startswith("/api/v1/fish/") and ".." not in path
    with urlopen(
        Request(
            origin + path, headers={"Authorization": "Bearer " + inputs["identity"]}
        ),
        timeout=30,
    ) as res:
        if "/knowledge-media/" in path:
            return dict(
                http=res.status,
                mime=res.headers.get_content_type(),
                cache=res.headers.get("Cache-Control"),
                **decode(res.read(10485761))
            )
        return json.load(res)


def decode(data):
    if len(data) > 10485760:
        raise ValueError("size")
    with Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as im:
        if im.width * im.height > 24000000 or getattr(im, "is_animated", False):
            raise ValueError("image")
        im.load()
        return dict(sha256=hashlib.sha256(data).hexdigest(), size=im.size, decoded=True)


with Connector(credentials=credentials, refresh_strategy="LAZY") as connector:
    engine = create_engine(
        "postgresql+pg8000://",
        creator=lambda: connector.connect(
            project + ":asia-east1:yujian-r3",
            "pg8000",
            user="r32_reader",
            password=inputs["pw"],
            db="yujian_r3",
            ip_type=IPTypes.PRIVATE,
        ),
    )
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "set transaction isolation level repeatable read read only"
        )

        def query(sql):
            return [dict(row) for row in conn.execute(text(sql)).mappings()]

        species = query("select s.id,s.name_cn " + r.species_sql + " order by s.id")
        live = {
            (x["species_id"], x["role"]): x
            for x in query(r.effective + "select * from live")
        }
        candidates = {
            (x["species_id"], x["role"])
            for x in query(r.effective + "select * from candidates")
        }
        history = query(
            "select object_name,species_id,asset_role,id from " + r.versions
        )
    engine.dispose()
path = "/api/v1/fish/species"
listing = {s["id"]: s for s in get(path)}
rows = []
objects = {}
for s in species:
    sid = s["id"]
    detail = get(path + "/" + sid + "/detail")
    for role in r.slots:
        row = dict(species_id=sid, name=s["name_cn"], role=role, state="unknown")
        rows.append(row)
        active = live.get((sid, role))
        if not active:
            row["ambiguous"] = (sid, role) in candidates
            if (sid, role) not in candidates:
                row.update(state="unbound")
            continue
        ref = active["ref"]
        key = active["obj"] if ref.isdigit() else r.legacy_key(active["obj"], sid)
        if not r.valid("asset", key, ""):
            continue
        fp = r.fingerprint(key)
        objects.setdefault(fp, []).append([sid, role])
        row.update(
            version=ref if ref.isdigit() else r.fingerprint(ref + active["obj"]),
            fingerprint=fp,
        )
        asset = detail["knowledge_assets"].get(role) or {}
        if role == "COVER_HERO":
            asset = detail["cover_assets"].get(role) or {}
            row["list_match"] = all(
                listing[sid].get(k) == detail.get(k)
                for k in (
                    "cover_hero_image",
                    "cover_hero_version_id",
                    "cover_hero_status",
                )
            )
        row.update(expected=asset.get("source_sha256"), projection=asset)
        url = asset.get("image_url") or (
            detail.get("cover_hero_image") if role == "COVER_HERO" else None
        )
        if url:
            try:
                row["media"] = get(url)
            except HTTPError as e:
                row["http"] = e.code
            except Exception as e:
                row["media_error"] = type(e).__name__
        try:
            blob = bucket.blob(key)
            blob.reload(timeout=10, retry=None)
            row["generation"] = blob.generation
            if blob.size > 10485760:
                raise ValueError("size")
            row.update(
                decode(
                    blob.download_as_bytes(
                        if_generation_match=blob.generation, timeout=15, retry=None
                    )
                )
            )
            if row.get("media", {}).get("sha256") == row["sha256"]:
                row["state"] = "ok"
        except r.NotFound:
            if "generation" not in row:
                row["state"] = "missing"
        except r.Forbidden:
            row["error"] = "403"
        except (ValueError, OSError, Image.DecompressionBombError):
            row["state"] = "broken"
        except Exception as e:
            row["error"] = type(e).__name__
    print(sid, Counter(x["state"] for x in rows), file=sys.stderr)
targets = {x["fingerprint"]: x for x in rows if x["state"] == "missing"}
sources = []
for name, prefix in [
    (bucket.name, "fish-assets/"),
    ("yujian-model-factory-571785698442", "fish-assets/"),
    ("yujian-model-factory-571785698442", "backup/"),
]:
    result = dict(bucket=name, prefix=prefix, matches=[], count=0)
    sources.append(result)
    try:
        for obj in client.list_blobs(name, prefix=prefix, versions=True):
            result["count"] += 1
            key = obj.name[obj.name.find("fish-assets/") :]
            if r.fingerprint(key) in targets and obj.size <= 10485760:
                result["matches"].append(
                    dict(
                        fp=r.fingerprint(key),
                        generation=obj.generation,
                        **decode(
                            obj.download_as_bytes(if_generation_match=obj.generation)
                        )
                    )
                )
    except Exception as e:
        result["error"] = type(e).__name__
print(
    json.dumps(
        dict(rows=rows, objects=objects, history=history, sources=sources),
        ensure_ascii=False,
    )
)
