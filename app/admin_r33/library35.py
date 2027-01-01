"""Private version store. Only the isolated composition root supplies an engine."""

import base64
import io
import uuid

from PIL import Image
from sqlalchemy import text
from core import check, encode, fingerprint, image, sha

engine = None


def execute(actor, action, body, raw):
    check(engine is not None, "未配置独立资产库", 403)
    with engine.begin() as db:

        def query(sql, **params):
            return db.execute(text(sql), params)

        if action == "r35-reviews":
            rows = query(
                """select a.key,a.meta,a.rev,case when a.key=:k then v.details
                         else jsonb_build_object('flag',v.details->'flag') end as details
                         from r35.asset a join r35.version v on v.key=a.key and v.n=a.live
                         where (a.meta->>'kind'='user' and a.key=:k) or
                         (a.meta->>'kind'='catch' and (:k='' or a.key=:k)
                         and exists(select from r35.visible_catch where 'catch/'||id=a.key))""",
                k=body["key"],
            )
            return dict(items=[dict(r) for r in rows.mappings()])
        if action == "r35-list":
            rows = query("""select a.*,v.details from r35.asset a join r35.version v
                         on v.key=a.key and v.n=a.live
                         where a.meta->>'kind' in ('still','swim','badge') order by a.key""")
            return dict(items=[dict(r) for r in rows.mappings()])
        if action == "r35-events":
            rows = query("""select key,actor,action,reason,before,after,rev,
                         created_at::text as time from r35.event e
                         where key not like 'catch/%' or exists(select from r35.visible_catch
                         where 'catch/'||id=e.key) order by seq desc""")
            return dict(items=[dict(r) for r in rows.mappings()])
        key = body["key"]
        if action == "r35-versions":
            rows = query(
                "select n,details from r35.version where key=:k and key not like 'user/%' and key not like 'catch/%' order by n desc",
                k=key,
            )
            return dict(items=[dict(r) for r in rows.mappings()])
        if action == "r35-media":
            content = query(
                "select content from r35.version where key=:k and n=:n",
                k=key,
                n=body["n"],
            ).scalar()
            check(content, "无可读图片", 404)
            with Image.open(io.BytesIO(content)) as im:
                im.thumbnail((body["size"],) * 2)
                out = io.BytesIO()
                im.save(out, "WEBP", quality=92)
                return dict(image=base64.b64encode(out.getvalue()).decode())
        check(
            action
            in (
                "r35-upload",
                "r35-publish",
                "r35-restore",
                "r35-config",
                "r35-review",
                "r35-account",
            ),
            status=403,
        )
        fields = {
            "r35-upload": {"mime"},
            "r35-config": {"speed", "tail", "dependency"},
            "r35-account": {"disabled"},
            "r35-review": {"note", "flag"},
        }
        check(
            set(body)
            == {"key", "kind", "expected", "reason", "request_id"}
            | fields.get(action, {"target"})
            and type(body["expected"]) is int
            and isinstance(body["reason"], str)
            and isinstance(body["request_id"], str),
            "参数不符合要求",
            422,
        )
        try:
            request = str(uuid.UUID(body["request_id"]))
        except ValueError:
            check(False, "请求标识无效", 422)
        query("select pg_advisory_xact_lock(hashtext(:id))", id=request)
        reason = body["reason"].strip()
        check(0 < len(reason) <= 150, "原因须为 1–150 字", 422)
        sig = fingerprint([actor, action, body, sha(raw)])
        row = (
            query("select * from r35.asset where key=:k for update", k=key)
            .mappings()
            .first()
        )
        check(row, "未知对象", 404)
        prior = query(
            "select digest,rev from r35.event where request=:id", id=request
        ).first()
        if prior:
            check(prior.digest == sig)
            return dict(rev=prior.rev)
        check(row["rev"] == body["expected"])
        kind = row["meta"]["kind"]
        check(kind == body["kind"], "类型不匹配", 422)
        old = live = row["live"]
        draft = row["draft"]
        rev = row["rev"] + 1
        details = content = None
        if action == "r35-upload":
            check(kind in ("still", "badge") and draft is None)
            check(body["mime"] in ("image/jpeg", "image/png", "image/webp"), status=415)
            check(
                not query(
                    "select 1 from r35.asset where meta->>'demo_sha256'=:sha limit 1",
                    sha=sha(raw),
                ).first(),
                "预览素材禁止上传",
                403,
            )
            content = image(raw, body["mime"])
            with Image.open(io.BytesIO(content)) as im:
                details = dict(
                    width=im.width,
                    height=im.height,
                    sha=sha(content),
                    source="lab_upload",
                )
            draft = rev
        elif action == "r35-config":
            check(kind == "swim")
            ref = row["meta"]["depends_on"]
            current = query(
                "select live from r35.asset where key=:k for share", k=ref
            ).scalar()
            check(current == body["dependency"], "鱼体已变更，请重新预览")
            speed, tail = body["speed"], body["tail"]
            check(
                all(type(v) in (int, float) and round(v, 1) == v for v in (speed, tail))
                and 0.3 <= speed <= 2
                and 0 <= tail <= 2,
                "参数越界",
                422,
            )
            details = dict(speed=speed, tail=tail, dependency=current)
            live = rev
        elif action == "r35-account":
            check(
                kind == "user"
                and row["meta"].get("authority") == "synthetic"
                and type(body["disabled"]) is bool,
                status=403,
            )
            changed = query(
                """update r35.lab_identity set disabled=:d,epoch=epoch+1
                            where 'user/'||id=:k and disabled<>:d returning epoch""",
                k=key,
                d=body["disabled"],
            ).first()
            check(changed)
        elif action == "r35-review":
            if kind == "catch":
                check(
                    query(
                        "select id from r35.visible_catch where 'catch/'||id=:k", k=key
                    ).first(),
                    status=404,
                )
            check(
                kind in ("user", "catch")
                and isinstance(body["note"], str)
                and len(body["note"]) <= 500
                and type(body["flag"]) is bool
            )
            details = dict(
                note=body["note"], flag=body["flag"] if kind == "catch" else False
            )
            live = rev
        else:
            check(kind in ("still", "badge"))
            target = body["target"]
            version = query(
                "select details,content from r35.version where key=:k and n=:n",
                k=key,
                n=target,
            ).first()
            check(version and sha(version.content) == version.details["sha"])
            check(
                version.details["source"] != "preview_only", "预览源禁止发布或恢复", 403
            )
            if action == "r35-publish":
                check(draft == target)
                draft = None
            else:
                check(
                    target != live
                    and query(
                        """select 1 from r35.event where key=:k
                      and action='r35-publish' and after=:n""",
                        k=key,
                        n=target,
                    ).first()
                )
            live = target
        if details is not None:
            query(
                "insert into r35.version values(:k,:n,:content,cast(:d as jsonb))",
                k=key,
                n=rev,
                content=content,
                d=encode(details),
            )
        query(
            "update r35.asset set rev=:r,live=:l,draft=:d where key=:k",
            k=key,
            r=rev,
            l=live,
            d=draft,
        )
        query(
            """insert into r35.event(request,digest,key,actor,action,reason,before,after,rev)
              values(:id,:sig,:k,:who,:action,:reason,:old,:live,:rev)""",
            id=request,
            sig=sig,
            k=key,
            who=sha(actor.encode())[:10],
            action=action,
            reason=reason,
            old=old,
            live=live,
            rev=rev,
        )
        return dict(rev=rev)
