import sys, io, uuid, time, base64
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, "/lab")
from rehearsal import *
from sqlalchemy import create_engine

engine = create_engine("postgresql+pg8000://postgres@127.0.0.1/r32_rehearsal")
with engine.begin() as c:
    for sql in [
        "create table accounts(id text primary key,disabled boolean,token_version int)",
        "insert into accounts values('dedicated-test',false,0)",
        "create table assets(id text primary key,slot text,content text,source text,digest text,generation int,state text,revision int,editor text,reviewer text)",
        "create unique index active on assets(slot) where state='ACTIVE'",
        "create table cards(slot text primary key,version text references assets(id),content text)",
        "create table audit(request text primary key,fingerprint text,actor text,action text,target text,prior int,result text,reason text,created timestamptz default now())",
    ]:
        c.exec_driver_sql(sql)


class Bucket(dict):
    def create(self, key, data):
        check(key not in self)
        self[key] = data
        return 1

    def read(self, key, generation):
        check(generation == 1)
        return self[key]


store = Bucket()
flow = Workflow(engine, store)
raw = io.BytesIO()
Image.new("RGB", (200, 160), "green").save(raw, "PNG")


def send(action, id="", v=0, actor=None, key=None, **kw):
    role = required[action]
    return flow.execute(
        (actor or role, [role], "secret"),
        action,
        id,
        dict(confirm=True, reason="test", issued=stamp, expected=v, **kw),
        "secret",
        key or str(uuid.uuid4()),
    )


stamp = time.time()


def denied(code, fn):
    try:
        fn()
    except HTTPException as e:
        assert e.status_code == code
    else:
        raise AssertionError()


denied(403, lambda: send("upload"))
flow.enabled = True
denied(413, lambda: decode(b"x" * 6000001))
denied(422, lambda: decode(b"not an image"))


def prepare(role, accept=True):
    kw = dict(
        role=role,
        species="carp",
        content="card",
        image=base64.b64encode(raw.getvalue()).decode(),
        key=str(uuid.uuid4()),
    )
    id = send("upload", **kw)["id"]
    assert id == send("upload", **kw)["id"]
    denied(409, lambda: send("upload", **(kw | {"content": "changed"})))
    send("submit", id, 1)
    denied(403, lambda: send("review", id, 2, actor="editor"))
    send("review", id, 2, visual=accept, content_ok=True)
    return id


rejected = prepare("HERO", False)
denied(409, lambda: send("publish", rejected, 3, active=None))
for slot in roles:
    a = prepare(slot)
    send("publish", a, 3, active=None)
    b = prepare(slot)
    good = store[b]
    store[b] = b"corrupt"
    denied(409, lambda: send("publish", b, 3, active=a))
    store[b] = good

    def publish(_):
        try:
            return send("publish", b, 3, active=a)["state"]
        except HTTPException as e:
            return e.status_code

    with ThreadPoolExecutor(2) as pool:
        assert set(pool.map(publish, range(2))) == {"ACTIVE", 409}
    send("restore", a, 5, active=b)
    with engine.connect() as c:
        assert (
            c.execute(
                text("select version from cards where slot=:s"), dict(s=slot)
            ).scalar()
            == a
        )
assert send("status", "dedicated-test", 0, disabled=True)["token_version"] == 1
denied(409, lambda: send("status", "dedicated-test", 0, disabled=False))
assert send("status", "dedicated-test", 1, disabled=False)["token_version"] == 2
print("PG15 isolated write rehearsal passed")
