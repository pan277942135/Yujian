"""One privately provisioned reviewer. The Legacy cookie remains required."""

import hashlib, hmac, json, os, secrets, sqlite3, time, re
from contextlib import closing
from .storage import target, dump, sha
from .geometry import require

COOKIE = "fp_review_session"
TTL = 3600


def provision(subject, password):
    if not re.fullmatch(r"[A-Za-z0-9_-]{3,80}", subject) or len(password) < 24:
        raise ValueError("Invalid reviewer")
    salt = secrets.token_hex(16)
    return dict(
        subject=subject, salt=salt, verifier=derive(password, salt), enabled=True
    )


def derive(password, salt):
    return hashlib.scrypt(
        password.encode(), salt=salt.encode(), n=16384, r=8, p=1
    ).hex()


def account():
    path = target().parent / "reviewer.json"
    require(
        path.is_file()
        and not path.is_symlink()
        and not path.stat().st_mode & 0o077
        and path.stat().st_uid == os.getuid(),
        "未配置个人访问",
        403,
    )
    a = json.loads(path.read_text())
    require(
        a.get("enabled") is True and re.fullmatch(r"[A-Za-z0-9_-]{3,80}", a["subject"]),
        "个人访问已停用",
        403,
    )
    return a


def connect():
    return sqlite3.connect(target().with_name("sessions.sqlite3"), timeout=3)


def init():
    with closing(connect()) as db:
        db.executescript("""create table if not exists session(id text primary key,account text,expires integer);
        create table if not exists audit(ts integer,action text);
        create table if not exists loaded(session text,display text,variant text,ts integer,primary key(session,display,variant));""")


def login(password):
    a = account()
    now = int(time.time())
    with closing(connect()) as db, db:
        db.execute("begin immediate")
        require(
            db.execute(
                "select count(*) from audit where action='failed' and ts>?",
                (now - 300,),
            ).fetchone()[0]
            < 6,
            "尝试过多，稍后重试",
            429,
        )
        ok = hmac.compare_digest(a["verifier"], derive(password, a["salt"]))
        db.execute(
            "insert into audit(ts,action) values(?,?)",
            (now, "login" if ok else "failed"),
        )
        if ok:
            token = secrets.token_urlsafe(32)
            db.execute("delete from session where expires<=?", (now,))
            db.execute("delete from loaded where ts<?", (now - TTL,))
            db.execute(
                "insert into session(id,account,expires) values(?,?,?)",
                (sha(token.encode()), sha(dump(a).encode()), now + TTL),
            )
    require(ok, "凭据错误", 401)
    return token


def web_session(owner, binding):
    """Called only by the verified Web service, after checking its passkey session."""
    a = account()
    require(hmac.compare_digest(owner, binding["owner"])
            and hmac.compare_digest(sha(a["subject"].encode()), binding["reviewer"]), "未授权", 403)
    now = int(time.time())
    with closing(connect()) as db, db:
        db.execute("insert into audit(ts,action) values(?,?)", (now, "web_login"))
        token = secrets.token_urlsafe(32)
        db.execute("delete from session where expires<=?", (now,))
        db.execute("delete from loaded where ts<?", (now - TTL,))
        db.execute("insert into session(id,account,expires) values(?,?,?)",
                   (sha(token.encode()), sha(dump(a).encode()), now+TTL))
    return token


def authenticate(token):
    a = account()
    sid = sha(token.encode())
    with closing(connect()) as db:
        require(
            db.execute(
                "select 1 from session where id=? and account=? and expires>?",
                (sid, sha(dump(a).encode()), time.time()),
            ).fetchone(),
            "会话失效",
            401,
        )
    return (
        a["subject"],
        "reviewer",
        hmac.digest(token.encode(), b"solo_csrf", "sha256").hex(),
    )


def logout(token):
    with closing(connect()) as db, db:
        db.execute("delete from session where id=?", (sha(token.encode()),))
        db.execute("insert into audit(ts,action) values(?,'logout')", (time.time(),))


def media_receipt(csrf, display, variant=None, *, mask=True):
    with closing(connect()) as db, db:
        if variant:
            db.execute(
                "insert or replace into loaded(session,display,variant,ts) values(?,?,?,?)",
                (csrf, display, variant, time.time()),
            )
        else:
            variants = {
                r[0]
                for r in db.execute(
                    "select variant from loaded where session=? and display=? and ts>?",
                    (csrf, display, time.time() - TTL),
                )
            }
            require(
                variants.intersection({"thumb", "media"})
                and (not mask or variants.intersection({"mask", "mask_thumb"})),
                "请先加载原图及蒙版",
                409,
            )
