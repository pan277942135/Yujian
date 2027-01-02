import sys, io, os, uuid, json, re

sys.path[:0] = ["/srv", "/tools", "/writer"]
from core import execute, sha
from permissions import grant
from sqlalchemy import create_engine, text
from PIL import Image
from types import SimpleNamespace
from fastapi import HTTPException
from google.api_core.exceptions import NotFound

admin = create_engine("postgresql+pg8000://postgres@127.0.0.1/yujian_r3")
with admin.begin() as db:
    c = db.connection.driver_connection.cursor()
    c.execute("create table users(id serial)")
    c.execute("create table fish_species(id text primary key,status text)")
    c.execute("create table species_catalog(species_key text)")
    c.execute("insert into fish_species values('demo','ACTIVE')")
    c.execute("insert into species_catalog values('demo')")
    for table in (
        "fish_cards",
        "fish_card_content_revisions",
        "fish_asset_import_batches",
        "fish_knowledge_asset_versions",
        "fish_knowledge_asset_reviews",
        "fish_knowledge_publication_audits",
    ):
        src = (
            open(
                "/models/"
                + ("cards.py" if table == "fish_cards" else "import_batch.py")
            )
            .read()
            .split('__tablename__ = "' + table + '"')[1]
            .split("\nclass ")[0]
        )
        cols = []
        for name, kind in re.findall(
            r"^    (\w+) = Column\(\s*(Integer|DateTime|String|Text|Boolean)", src, re.M
        ):
            cols.append(
                name
                + " "
                + (
                    "serial primary key"
                    if name == "id"
                    else dict(
                        Integer="integer", DateTime="timestamptz", Boolean="boolean"
                    ).get(kind, "text")
                )
            )
        c.execute("create table " + table + "(" + ",".join(cols) + ")")
    c.execute(
        "create unique index active_card on fish_cards(species_id,card_type) where status='ACTIVE'"
    )
    c.execute(
        "insert into fish_cards(species_id,card_type,title,image_url,description,sort_order,status,content_revision) values('demo','GEAR','测试','/api/v1/fish/knowledge-media/demo/gear/gear.webp','原文案',1,'ACTIVE',1)"
    )
    grant(c, "x" * 44)

engine = create_engine("postgresql+pg8000://r33_writer@127.0.0.1/yujian_r3")


def png(color):
    out = io.BytesIO()
    Image.new("RGB", (360, 240), color).save(out, "PNG")
    return out.getvalue()


class Blob:
    def __init__(self, key):
        self.key = key

    def reload(self, **kw):
        if self.key not in store:
            raise NotFound("missing")
        self.generation = 1
        self.size = len(store[self.key])

    def download_as_bytes(self, if_generation_match, **kw):
        assert if_generation_match == 1
        return store[self.key]

    def upload_from_string(self, data, if_generation_match, **kw):
        assert if_generation_match == 0 and self.key not in store
        store[self.key] = data
        self.reload()


store = {"fish-assets/demo/cards/gear.webp": png("red")}
bucket = SimpleNamespace(blob=Blob, name="lab")


def call(action, body, raw=b""):
    return execute(engine, bucket, "owner:demo", action, body, raw)


def run(role):
    ids = dict(species_id="demo", role=role)

    def read():
        return call("history", ids)

    def body(target=""):
        return dict(
            **ids,
            expected=read()["expected"],
            target=target,
            reason="lab",
            request_id=str(uuid.uuid4()),
            mime="image/png"
        )

    first = read()
    draft = body()
    if role == "GEAR":
        draft.update(title="新标题", description='{"gear":"钓竿"}')
        assert not first["content_allowed"]
        try:
            call("upload", draft, png("blue"))
        except HTTPException as err:
            assert err.status_code == 403
        else:
            raise AssertionError("unexpected content access")
        with admin.begin() as conn:
            conn.exec_driver_sql("grant insert,select(id) on fish_card_content_revisions to r33_writer")
            conn.exec_driver_sql("grant usage on sequence fish_card_content_revisions_id_seq to r33_writer")
    saved = call("upload", draft, png("blue"))
    assert (
        saved == call("upload", draft, png("blue"))
        and read()["expected"] == first["expected"]
    )
    journal = call("journal", {})
    assert not journal["truncated"] and journal["items"][0]["pending"]
    assert journal["items"][0]["key"] == "demo/" + role
    assert journal["items"][0]["actor"] == sha(b"owner:demo")[:10]
    assert "media" not in journal["items"][0] and "payload" not in journal["items"][0]
    attempt = body(saved["id"])
    pub = call("publish", attempt)
    assert pub["state"] == "ACTIVE" and read()["url"] == pub["url"]
    if role == "GEAR":
        assert read()["title"] == "新标题"
        with admin.begin() as conn:
            assert conn.exec_driver_sql("select content_revision from fish_card_content_revisions").scalar_one() == 2
    assert call("publish", attempt) == pub
    journal = call("journal", {})["items"]
    assert not journal[1]["pending"] and journal[0]["result"] == "ACTIVE"
    assert not read()["locked"]
    try:
        call("upload", dict(draft, request_id=str(uuid.uuid4())), png("green"))
    except HTTPException as err:
        assert err.status_code == 409
    else:
        raise AssertionError()
    if first["current"]:
        restore = call("restore", body(attempt["request_id"]))
        assert read()["title"] == first["title"]
        assert restore["state"] == "ACTIVE" and read()["url"] == first["url"]


for role in ("GEAR", "COVER_HERO", "COVER_HERO"):
    run(role)
print(
    "Writer SQL, grants, immutable upload, replay, conflict, legacy and versioned restore passed",
    flush=True,
)
if __name__ == "__main__" and os.getenv("BROWSER"):
    os.environ.update(WRITER="fixture", PROOF="test", SUBJECT=sha(b"test"))
    from web import bridge

    from target import target, instance
    os.environ.update(INSTANCE=instance, DB_NAME=target["database"], BUCKET=target["bucket"])
    import writer

    os.environ.update(AUDIENCE="fixture", REGISTRY_GENERATION="1")
    bridge.fetch_id_token = lambda request, url: "web-test"
    writer.verify_oauth2_token = lambda token, req, audience: dict(
        email="yujian-r32-web@" + writer.P + ".iam.gserviceaccount.com",
        email_verified=token == "web-test" and audience == "fixture",
    )

    def blob(key):
        if key == "r323-passkey-registry":
            return SimpleNamespace(
                metadata=registry.metadata, generation=1, reload=lambda **kw: None
            )
        return Blob(key)

    bucket.blob = blob
    writer.resources = lambda: (engine, bucket)

    def request(url, headers, data, **kwargs):
        assert url == "fixture/execute"
        signature = headers["X-Proof"]
        token = headers["X-Identity"]
        for payload, identity in ((data + b"x", token), (data, "other")):
            try:
                writer.process(payload, identity, signature)
            except HTTPException as err:
                assert err.status_code == 403
            else:
                raise AssertionError()
        result = writer.process(data, token, signature)
        return SimpleNamespace(status_code=200, json=lambda: result)

    bridge.requests = SimpleNamespace(post=request)
    source = (
        open("/checks/web/fixture.py")
        .read()
        .replace("8183", "8393")
        .replace(
            "uvicorn.run(",
            """registry=reg
web.reader.query=lambda sql,**kw: [dict(id="demo",name_cn="测试",role="GEAR",ref=None,obj=None,ambiguous=False)] if "cross join" in sql else []
uvicorn.run(""",
        )
    )
    exec(source)
