"""In-process negative controls, strictly inside the temporary browser fixture."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import secrets
import uuid
import io

from PIL import Image
from sqlalchemy import text
from fastapi import HTTPException
from core import image


def reject(fn, *codes):
    try:
        fn()
    except HTTPException as exc:
        assert exc.status_code in codes, exc
    else:
        raise AssertionError("Expected rejection")


def run(admin, web, library, png, call):
    def inventory():
        return web.slot_inventory()["items"]

    rows = inventory()
    assert Counter(r["state"] for r in rows) == {
        "存在": 13,
        "旧链接冲突": 68,
        "当前缺失": 17,
        "未绑定": 19,
        "绑定冲突": 3,
    }
    with admin.begin() as db:
        db.execute(text("update fish_species set status='ACTIVE' where id='demo'"))
    assert len(inventory()) == 126
    with admin.begin() as db:
        db.execute(text("update fish_species set status='INACTIVE' where id='demo'"))
    assert len(inventory()) == 120

    def uid():
        return str(uuid.uuid4())

    slot = dict(species_id="silver_carp", role="COVER_HERO")
    initial = call("history", slot)
    body = dict(
        **slot,
        expected=initial["expected"],
        reason="probe",
        target="",
        mime="image/png",
        request_id=uid(),
    )
    raw = png("blue")
    for reason in ("   ", "a" * 151):
        reject(lambda: call("upload", dict(body, reason=reason), raw), 400)
    reject(lambda: image(raw, "image/jpeg"), 422)
    reject(lambda: image(b"not an image", "image/png"), 422)
    reject(lambda: image(bytes(10485761), "image/png"), 413)
    frames = io.BytesIO()
    Image.new("RGB", (2, 2), "blue").save(
        frames, "PNG", save_all=True, append_images=[Image.new("RGB", (2, 2), "red")]
    )
    reject(lambda: image(frames.getvalue(), "image/png"), 422)

    def op(action, data, content=b""):
        return library.execute("synthetic:operator", "r35-" + action, data, content)

    def intent(key, rev=0, **kw):
        return dict(
            key=key,
            kind=key.split("/")[0],
            expected=rev,
            reason="lab",
            request_id=uid(),
            **kw,
        )

    for speed, tail in ((0.2, 1), (2.1, 0), (1, 2.1), (1, -0.1), (1.11, 1)):
        reject(
            lambda: op(
                "config",
                intent("swim/silver_carp", dependency=0, speed=speed, tail=tail),
            ),
            422,
        )
    reject(
        lambda: op(
            "config", intent("swim/silver_carp", dependency=1, speed=0.3, tail=0)
        ),
        409,
    )
    reject(
        lambda: op(
            "upload",
            dict(intent("still/silver_carp", mime="image/png"), kind="badge"),
            raw,
        ),
        422,
    )
    reject(lambda: op("restore", intent("still/silver_carp", target=0)), 403)
    reject(lambda: op("review", intent("catch/f30", note="", flag=True)), 404)
    review = intent("user/u23", note="合成并发", flag=False)
    first = op("review", review)
    assert first == op("review", review)
    reject(lambda: op("review", dict(review, note="different")), 409)

    def concurrent(i):
        try:
            return op("review", intent("user/u23", 1, note=str(i), flag=False))["rev"]
        except HTTPException as exc:
            return exc.status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(concurrent, [1, 2])) == [2, 409]

    # Synthetic session issuance and validation share the same authority as account writes.
    with admin.begin() as db:
        db.execute(
            text(
                "create table r35.lab_session(token text primary key,subject text,epoch bigint)"
            )
        )

    def login():
        token = secrets.token_urlsafe(24)
        with admin.begin() as db:
            created = db.execute(
                text("""insert into r35.lab_session
                select :token,id,epoch from r35.lab_identity where id='u24' and not disabled"""),
                dict(token=token),
            )
            return token if created.rowcount else None

    def valid(token):
        with admin.begin() as db:
            return db.execute(
                text("""select exists(select from r35.lab_session s
                join r35.lab_identity i on s.subject=i.id and s.epoch=i.epoch
                where s.token=:token and not i.disabled)"""),
                dict(token=token),
            ).scalar()

    prior = login()
    assert valid(prior)
    op("account", intent("user/u24", disabled=True))
    assert not valid(prior) and login() is None
    op("account", intent("user/u24", 1, disabled=False))
    assert not valid(prior) and valid(login())
    print(
        "PG inventory changes, image guards, review concurrency, replay, account session invalidation passed",
        flush=True,
    )
