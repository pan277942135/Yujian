"""Slot transactions. All external identities must be checked before entering here."""

import hashlib, io, json, re, secrets, uuid
from PIL import Image, ImageOps
from fastapi import HTTPException
from sqlalchemy import text
from google.api_core.exceptions import NotFound

ROLES = "COVER_HERO HERO IDENTIFICATION ECO GEAR SKILL".split()
V = "fish_knowledge_asset_versions"
C = "fish_cards"
A = "fish_knowledge_publication_audits"
R = "fish_knowledge_asset_reviews"
B = "fish_asset_import_batches"
LIMIT = 10485760


def check(value, msg="槽位状态已变化，请重新加载", status=409):
    if not value:
        raise HTTPException(status, msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(d):
    return json.dumps(d, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def fingerprint(d):
    return sha(encode(d).encode())


def image(raw, mime=None):
    check(0 < len(raw) <= LIMIT, "文件超过 10 MiB", 413)
    try:
        with Image.open(io.BytesIO(raw), formats=["JPEG", "PNG", "WEBP"]) as im:
            check(
                im.width * im.height <= 24000000
                and im.n_frames == 1
                and (not mime or Image.MIME[im.format] == mime),
                "格式、像素或动画不符合要求",
                422,
            )
            im.load()
            if not mime:
                return
            clean = ImageOps.exif_transpose(im).convert("RGBA")
            clean.info.clear()
            stream = io.BytesIO()
            clean.save(stream, "WEBP", quality=94, method=4)
            data = stream.getvalue()
            check(len(data) <= LIMIT, "编码后超过限制", 413)
            return data
    except (ValueError, OSError, Image.DecompressionBombError):
        raise HTTPException(422, "图片无法解码")


def single(rows):
    check(len(rows) <= 1, "多重绑定，已阻止操作")
    return rows[0] if rows else None


class Slot:
    def __init__(self, db, bucket, sid, role):
        check(
            re.fullmatch("[a-zA-Z0-9_-]{1,128}", sid) and role in ROLES, "无效槽位", 400
        )
        self.db, self.bucket, self.sid, self.role = db, bucket, sid, role
        self.prefix = f"/api/v1/fish/knowledge-media/{sid}/{role.lower()}/"
        self.directory = (
            f"fish-assets/fish-knowledge/{sid}/"
            + ("ecology" if role == "ECO" else role.lower())
            + "/"
        )
        self.slot = sid + "/" + role

    def q(self, sql, **params):
        result = self.db.execute(
            text(sql), dict(sid=self.sid, role=self.role, slot=self.slot, **params)
        )
        if result.returns_rows:
            return [dict(r) for r in result.mappings()]
        check(result.rowcount == 1)

    def insert(self, table, **data):
        fields = ",".join(data)
        placeholders = ",".join(":" + k for k in data)
        return self.q(
            f"insert into {table} ({fields},created_at) values ({placeholders},now()) returning id",
            **data,
        )[0]["id"]

    def current(self, lock=False):
        end = " for update" if lock else ""
        check(
            self.q(
                "select s.id from fish_species s join species_catalog c on c.species_key=s.id where s.id=:sid and s.status='ACTIVE'"
            ),
            "不在目录中",
        )
        version = single(
            self.q(
                f"""select id,version,image_url,object_name,sha256 from {V} where species_id=:sid and status='ACTIVE'
        and coalesce(nullif(asset_role,''),case when asset_type='COVER' then 'COVER_LIST' else asset_type end)=:role"""
                + end
            )
        )
        card = None
        if self.role != "COVER_HERO":
            card = single(
                self.q(
                    """select id,card_type,title,description,sort_order,content_revision,asset_version_id,image_url from fish_cards where species_id=:sid and status='ACTIVE' and
            (case card_type when 'ECOLOGY' then 'ECO' when 'RECORD' then 'GEAR' when 'FISHING' then 'SKILL' else card_type end)=:role"""
                    + end
                )
            )
            check(
                card
                and card["description"].strip()
                and card["description"].strip() != "{}",
                "没有可保留的有效卡片文案",
            )
            check(
                card["asset_version_id"] == (version or {}).get("id")
                and (not version or version["image_url"] == card["image_url"]),
                "卡片与版本绑定冲突",
            )
            if version:
                check(
                    len(
                        self.q(
                            "select id from fish_cards where asset_version_id=:v" + end,
                            v=version["id"],
                        )
                    )
                    == 1
                )
        ref = version or card or {}
        url = ref.get("image_url", "")
        obj = ref.get("object_name")
        if not version and card:
            check(url.startswith(self.prefix), "旧图路径不受支持")
            name = url[len(self.prefix) :]
            if re.fullmatch("v[0-9]+[.]webp", name):
                obj = (
                    f"fish-assets/fish-knowledge/{self.sid}/{self.role.lower()}/{name}"
                )
            elif name == self.role.lower() + ".webp":
                obj = f"fish-assets/{self.sid}/cards/{name}"
            else:
                check(False, "无法安全识别旧图")
        content = (
            {
                k: card[k]
                for k in (
                    "title",
                    "description",
                    "sort_order",
                    "content_revision",
                    "card_type",
                )
            }
            if card
            else {}
        )
        return dict(
            version=(version or {}).get("id"),
            card=(card or {}).get("id"),
            content=content,
            url=url,
            obj=obj,
        )

    def media(self, obj, expected=None):
        check(
            obj
            and (
                obj.startswith("fish-assets/fish-knowledge/" + self.sid + "/")
                or obj.startswith("fish-assets/" + self.sid + "/cards/")
            )
            and ".." not in obj
        )
        blob = self.bucket.blob(obj)
        blob.reload(timeout=8)
        check(blob.size <= LIMIT)
        data = blob.download_as_bytes(if_generation_match=blob.generation, timeout=15)
        image(data)
        result = dict(obj=obj, generation=str(blob.generation), sha=sha(data))
        if expected:
            check(all(result[k] == expected[k] for k in result), "图片代次或摘要已变化")
        return result

    def events(self):
        return [
            json.loads(r["payload"])
            for r in self.q(
                "select payload from r33.events where slot=:slot order by seq desc"
            )
        ]

    def check_readback(self):
        last = self.q("""select b.result from r33.events e left join r33.readback b on b.id=e.id
                         where slot=:slot and (e.payload::json->>'action') in ('publish','restore')
                         order by seq desc limit 1""")
        return bool(last and last[0]["result"] != "ACTIVE")

    def content_allowed(self):
        return self.role != "COVER_HERO" and self.q("""
            select coalesce(has_table_privilege(to_regclass('public.fish_card_content_revisions'), 'INSERT'),false) ok
        """)[0]["ok"]

    def history(self):
        current = self.current()
        records = self.events()
        used = {r["target"] for r in records if r["action"] == "publish"}
        entries = []
        for r in records:
            if r["action"] == "upload":
                if r["id"] in used or r["expected"] != fingerprint(current):
                    continue
                kind = "publish"
                item = r["media"]
            else:
                item = r.get("before")
                if (
                    not item
                    or item["obj"] == current["obj"]
                    or str(item.get("version")) == "211"
                ):
                    continue
                kind = "restore"
            entries.append(
                dict(
                    id=r["id"],
                    action=kind,
                    sha=item["sha"],
                    content=item.get("content"),
                    reason=r["reason"],
                    time=r["time"],
                    ref=item.get("version")
                    or ("c" + str(item["card"]) if item.get("card") else None),
                )
            )
        return dict(
            content_allowed=self.content_allowed(),
            locked=self.check_readback(),
            expected=fingerprint(current),
            title=current["content"].get("title"),
            description=current["content"].get("description"),
            entries=entries,
            current=current["version"]
            or ("c" + str(current["card"]) if current["card"] else None),
            url=current["url"],
        )

    def save(self, raw, mime):
        data = image(raw, mime)
        number = 100000 + secrets.randbelow(900000000)
        name = f"v{number}.webp"
        obj = self.directory + name
        blob = self.bucket.blob(obj)
        blob.upload_from_string(
            data, content_type="image/webp", if_generation_match=0, timeout=20
        )
        return dict(
            **self.media(
                obj, dict(obj=obj, generation=str(blob.generation), sha=sha(data))
            ),
            number=number,
            url=self.prefix + name,
            source=sha(raw),
        )

    def snapshot(self, current):
        if not current["obj"]:
            return None
        if not current["version"] and self.q(
            f"select id from {V} where species_id=:sid and image_url=:url",
            url=current["url"],
        ):
            return None
        try:
            return current | self.media(current["obj"])
        except NotFound:
            return None

    def activate(self, previous, m, actor, reason, request_id, restore):
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc)
        content = m.get("content", previous["content"])
        self.media(m["obj"], m)
        if previous["card"]:
            self.q(
                "update fish_cards set status='DRAFT',updated_at=now() where id=:id and species_id=:sid and status='ACTIVE'",
                id=previous["card"],
            )
        if previous["version"]:
            self.q(
                f"update {V} set status='ARCHIVED',updated_at=now() where id=:id and species_id=:sid and status='ACTIVE'",
                id=previous["version"],
            )
        if restore:
            check(content == previous["content"] or self.content_allowed(), "缺少文案回退权限")
            vid, cid = m["version"], m["card"]
            if vid:
                self.q(
                    f"update {V} set status='ACTIVE',updated_at=now() where species_id=:sid and id=:id and status='ARCHIVED' and object_name=:obj and image_url=:url",
                    id=vid,
                    obj=m["obj"],
                    url=m["url"],
                )
            else:
                check(
                    not self.q(f"select id from {V} where image_url=:url", url=m["url"])
                )
            if cid:
                self.q(
                    "update fish_cards set status='ACTIVE',updated_at=now() where species_id=:sid and id=:id and status='DRAFT' and image_url=:url",
                    id=cid,
                    url=m["url"],
                )
        else:
            batch = "r33-" + request_id
            self.insert(
                B,
                batch_id=batch,
                source_gcs_uri="gs://" + self.bucket.name + "/" + m["obj"],
                status="COMPLETED",
                created_by=actor,
                updated_at=now,
                total_files=1,
                recognized_files=1,
                valid_files=1,
                warning_files=0,
                failed_files=0,
                species_count=1,
                error_summary="{}",
                result_json="{}",
                warnings_acknowledged=False,
            )
            meta = dict(
                source_sha256=m["source"],
                derived_sha256=m["sha"],
                gcs_generation=m["generation"],
            )
            vid = self.insert(
                V,
                species_id=self.sid,
                asset_type="COVER" if self.role == "COVER_HERO" else self.role,
                asset_role=self.role,
                version=m["number"],
                object_name=m["obj"],
                image_url=m["url"],
                status="ACTIVE",
                sha256=m["source"],
                metadata_json=encode(meta),
                batch_id=batch,
                updated_at=now,
            )
            cid = None
            if previous["card"]:
                cid = self.insert(
                    C,
                    species_id=self.sid,
                    **content,
                    image_url=m["url"],
                    status="ACTIVE",
                    asset_version_id=vid,
                    updated_at=now,
                )
                if content != previous["content"]:
                    check(self.content_allowed(), "缺少文案发布权限")
                    self.insert("fish_card_content_revisions", card_id=cid, asset_version_id=vid,
                                content_revision=content["content_revision"], title=content["title"],
                                description=content["description"], image_url=m["url"], created_by=actor)
            self.insert(
                R,
                batch_id=batch,
                species_id=self.sid,
                asset_role=self.role,
                version_id=vid,
                source_filename="upload",
                source_sha256=m["source"],
                derived_media_sha256=m["sha"],
                object_name=m["obj"],
                object_generation=m["generation"],
                validation_result="PASS",
                validation_warnings_json="[]",
                visual_qa_result="PASS",
                content_qa_result="PASS",
                review_note=reason,
                reviewer=actor,
                visual_qa_note=reason,
                visual_qa_reviewer=actor,
                visual_qa_reviewed_at=now,
                content_qa_note=reason,
                content_qa_reviewer=actor,
                content_qa_reviewed_at=now,
                binding_id=cid,
                binding_status="ACTIVE",
                binding_image_url=m["url"],
                cms_content_sha256=fingerprint(content),
                asset_status="ACTIVE",
                reviewed_at=now,
                frozen_at=now,
            )
        after = self.current(True)
        check(
            after
            == dict(
                version=vid,
                card=cid,
                content=content,
                url=m["url"],
                obj=m["obj"],
            )
        )
        if vid:
            self.insert(
                A,
                species_id=self.sid,
                asset_role=self.role,
                asset_version_id=vid,
                card_id=cid,
                previous_version_id=previous["version"],
                previous_card_id=previous["card"],
                publication_status="ACTIVE",
                validation_json=encode(
                    dict(
                        request_id=request_id,
                        reason=reason,
                        sha=m["sha"],
                        generation=m["generation"],
                        restore=restore,
                    )
                ),
                actor=actor,
            )
        return after

    def change(self, actor, action, body, raw):
        check(
            action in ("upload", "publish", "restore")
            and (set(body) - ({"title","description"} if action == "upload" else set()))
            == {
                "species_id",
                "role",
                "request_id",
                "expected",
                "reason",
                "target",
                "mime",
            }
            and all(isinstance(v, str) for v in body.values()),
            "参数错误",
            400,
        )
        key = body["request_id"]
        check(
            str(uuid.UUID(key)) == key and 0 < len(body["reason"].strip()) <= 150,
            "请填写变更原因",
            400,
        )
        signature = fingerprint([actor, action, body, sha(raw)])
        self.q("select pg_advisory_xact_lock(hashtext(:slot))")
        prior = self.q("select payload from r33.events where id=:id", id=key)
        if prior:
            event = json.loads(prior[0]["payload"])
            check(event["signature"] == signature)
            return event
        check(not self.check_readback(), "上次回读异常，已锁定槽位，需核对")
        current = self.current(True)
        check(fingerprint(current) == body["expected"])
        event = dict(
            action=action,
            actor=actor,
            signature=signature,
            id=key,
            expected=body["expected"],
            target=body["target"],
            reason=body["reason"],
            time=self.q(
                "select to_char(now() at time zone 'UTC','YYYY-MM-DD HH24:MI UTC') as stamp"
            )[0]["stamp"],
        )
        if action == "upload":
            edited = None
            if "title" in body or "description" in body:
                check(self.content_allowed(), "未授权文案修订", 403)
                title = body.get("title", "").strip()
                description = body.get("description", "").strip()
                try:
                    structured = json.loads(description)
                except ValueError:
                    structured = None
                check(0 < len(title) <= 256 and isinstance(structured, dict) and structured
                      and len(description.encode()) <= 6000, "请填写标题和有效的知识卡 JSON 对象", 400)
                edited = dict(current["content"], title=title, description=description,
                              content_revision=current["content"]["content_revision"] + 1)
            event["media"] = self.save(raw, body["mime"])
            if edited:
                event["media"]["content"] = edited
        else:
            records = self.events()
            selected = next((r for r in records if r["id"] == body["target"]), None)
            check(selected)
            restore = action == "restore"
            if restore:
                media = selected.get("before")
                check(
                    media
                    and media["obj"] != current["obj"]
                    and str(media.get("version")) != "211"
                )
            else:
                check(
                    selected["action"] == "upload"
                    and selected["expected"] == body["expected"]
                    and not any(r["target"] == selected["id"] for r in records)
                )
                media = selected["media"]
            event["before"] = self.snapshot(current)
            event["prior"] = current
            event["after"] = self.activate(
                current, media, actor, body["reason"], key, restore
            )
            event["media"] = media
        self.q(
            "insert into r33.events(id,slot,payload) values(:key,:slot,:data)",
            key=key,
            data=encode(event),
        )
        return event


def execute(engine, bucket, actor, action, body, raw=b""):
    if action == "journal":
        with engine.begin() as db:
            rows = db.execute(
                text("""select e.slot,e.payload,b.result from r33.events e
                left join r33.readback b on b.id=e.id order by e.seq desc limit 501""")
            )
            items = []
            used = set()
            advanced = set()
            for slot, payload, result in rows:
                r = json.loads(payload)
                if r["action"] == "publish":
                    used.add(r["target"])
                if r["action"] != "upload":
                    advanced.add(slot)
                items.append(
                    dict(
                        key=slot,
                        actor=sha(r["actor"].encode())[:10],
                        action=r["action"],
                        reason=r["reason"],
                        time=r["time"],
                        before=(r.get("prior") or {}).get("version"),
                        after=(r.get("after") or {}).get("version"),
                        pending=slot not in advanced
                        and r["action"] == "upload"
                        and r["id"] not in used,
                        result=result,
                    )
                )
            return dict(items=items[:500], truncated=len(items) > 500)
    args = bucket, body["species_id"], body["role"]
    with engine.begin() as db:
        slot = Slot(db, *args)
        if action == "history":
            return slot.history()
        if action == "preview":
            import base64

            event = next((v for v in slot.events() if v["id"] == body["id"]), None)
            check(event)
            media = event["media"] if event["action"] == "upload" else event["before"]
            check(media)
            slot.media(media["obj"], media)
            data = bucket.blob(media["obj"]).download_as_bytes(
                if_generation_match=int(media["generation"]), timeout=15
            )
            with Image.open(io.BytesIO(data)) as im:
                im.thumbnail((800, 800))
                out = io.BytesIO()
                im.save(out, "WEBP", quality=90)
                return dict(image=base64.b64encode(out.getvalue()).decode())
        event = slot.change(actor, action, body, raw)
    result = dict(id=event["id"], sha=event["media"]["sha"], state="DRAFT")
    if action != "upload":
        result.update(
            state="FAILED_AFTER_COMMIT",
            url=event["after"]["url"],
            version=event["after"]["version"],
        )
        try:
            with engine.begin() as db:
                slot = Slot(db, *args)
                check(slot.current() == event["after"])
                slot.media(event["media"]["obj"], event["media"])
                result["state"] = "ACTIVE"
        except Exception:
            pass
        with engine.begin() as db:
            db.execute(
                text(
                    "insert into r33.readback(id,result) values(:id,:result) on conflict do nothing"
                ),
                dict(id=event["id"], result=result["state"]),
            )
    return result
