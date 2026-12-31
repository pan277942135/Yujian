"""Requires isolated PG15, no network outside the test namespace."""

import io, sys, uuid
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from sqlalchemy import create_engine, text

sys.path.insert(0, "/lab")
from lab import Lab, Conflict, ROLES, normalize


class Bucket(dict):
    fail = False

    def create(self, key, data):
        if self.fail:
            raise OSError()
        assert key not in self
        self[key] = data
        return len(self)

    def read(self, key, generation):
        assert list(self)[generation - 1] == key
        return self[key]


engine = create_engine("postgresql+pg8000://postgres@127.0.0.1/r33_lab")
store = Bucket()
lab = Lab(engine, store, dict(a="editor", b="reviewer", c="publisher"))
with engine.begin() as c:
    for role in ROLES:
        c.execute(
            text("insert into slots values(:s,null,'保留文案')"), dict(s="demo/" + role)
        )


def send(
    action,
    target,
    prior=None,
    actor=None,
    role="HERO",
    key=None,
    raw=b"",
    verified=True,
    readback=None,
    approve=True,
):
    key = key or str(uuid.uuid4())
    actor = (
        actor
        or dict(upload="a", submit="a", review="b", publish="c", restore="c")[action]
    )
    body = dict(
        action=action,
        request_id=key,
        species_id="demo",
        role=role,
        expected_active_version=prior,
        reason="测试",
        target=target,
        mime="image/png",
        approve=approve,
    )
    return lab.execute(actor, key, body, raw, verified, readback)


def denied(fn, error=Conflict):
    try:
        fn()
    except error:
        return
    raise AssertionError("accepted")


def png(n):
    data = io.BytesIO()
    Image.new("RGBA", (320, 256), (n, 80, 130, 120)).save(data, "PNG")
    return data.getvalue()


def prepare(target, prior, n, role="HERO"):
    kwargs = dict(role=role)
    assert send("upload", target, prior, raw=png(n), **kwargs) == "DRAFT"
    denied(lambda: send("publish", target, prior, **kwargs))
    send("submit", target, prior, **kwargs)
    denied(lambda: send("review", target, prior, actor="a", **kwargs))
    send("review", target, prior, **kwargs)
    denied(lambda: send("publish", target, prior, verified=False, **kwargs))


denied(lambda: normalize(png(1), "image/jpeg"))
denied(lambda: normalize(b"x" * 10485761, "image/png"))
store.fail = True
denied(lambda: send("upload", "first", raw=png(1)), OSError)
store.fail = False
for role in ROLES:
    prepare(role, None, 1, role)
    assert send("publish", role, role=role) == "ACTIVE"
prepare("second", "HERO", 2)
prepare("third", "HERO", 3)


def race(target):
    try:
        return send("publish", target, "HERO", key=target, readback=lambda: False)
    except Conflict:
        return "conflict"


with ThreadPoolExecutor(2) as pool:
    results = list(pool.map(race, ["second", "third"]))
assert sorted(results) == ["FAILED_AFTER_COMMIT", "conflict"]
winner = ["second", "third"][results.index("FAILED_AFTER_COMMIT")]
assert send("publish", winner, "HERO", key=winner) == "FAILED_AFTER_COMMIT"
denied(lambda: send("publish", winner, None, key=winner))
denied(lambda: send("restore", "HERO", "stale"))
assert send("restore", "HERO", winner) == "ACTIVE"
with engine.connect() as c:
    assert (
        c.exec_driver_sql(
            "select count(*) from slots where content='保留文案' and slot='demo/'||active"
        ).scalar()
        == 6
    )
print(
    "R33 synthetic six slots, review, storage fault, conflict, committed failure, replay and restore passed"
)
