"""R3.1 additive staging migration and typed data-only transfer. No source SQL on Cloud SQL."""

import json
import re
from collections import Counter
from datetime import datetime
from urllib.parse import unquote, urlsplit

from sqlalchemy import DateTime, func, inspect, select, text

from app import db, fish_knowledge, models  # noqa: F401
from app.fish_knowledge import import_batch  # noqa: F401
from app.fish_knowledge.cards import normalize_card_type
from app.fish_knowledge.gallery import managed_knowledge_asset_url
from app.platform import models as platform  # noqa: F401

OLD_BUCKET = "yujian-model-factory-571785698442"
PREFIXES = (
    "user_avatars",
    "user_catches",
    "fish-assets",
    "fish-bside",
    "bside-assets",
    "fish_knowledge",
)
VERSION = "gcp-r3.1"
# Never select tables by prefix. Importing the console also registers training
# tables such as fish_presence_results in this shared SQLAlchemy metadata.
HISTORY_TABLES = (
    "bside_background",
    "bside_outline_style",
    "fish_asset_import_batches",
    "species_catalog",
    "users",
    "bside_background_outline_profile",
    "fish_catches",
    "fish_species",
    "user_privacy_audit",
    "user_privacy_settings",
    "fish_asset_import_items",
    "fish_bside_job",
    "fish_fishing",
    "fish_gallery",
    "fish_knowledge_asset_versions",
    "fish_profile",
    "fish_ranking",
    "fish_similarity",
    "fish_species_cover",
    "fish_video",
    "fish_cards",
    "fish_knowledge_asset_reviews",
    "fish_card_content_revisions",
    "fish_knowledge_asset_qa_audits",
    "fish_knowledge_publication_audits",
)
WRITE_TARGETS = ("feedback_events", "inference_assets")


def tables():
    return [db.Base.metadata.tables[name] for name in HISTORY_TABLES]


def counts(conn):
    return {t.name: conn.scalar(select(func.count()).select_from(t)) for t in tables()}


def sequences(conn):
    for table in tables():
        for col in table.primary_key:
            if col.autoincrement is not True and col is not table.autoincrement_column:
                continue
            seq = conn.scalar(
                text("select pg_get_serial_sequence(:t,:c)"),
                dict(t=table.name, c=col.name),
            )
            if seq:
                high = conn.scalar(select(func.max(col)))
                if high:
                    conn.execute(
                        text("SELECT setval(CAST(:s AS regclass),:n,true)"),
                        dict(s=seq, n=high),
                    )


def mappings(conn):
    conn.exec_driver_sql("""CREATE TABLE IF NOT EXISTS r3_source_map(
        source_system text NOT NULL, entity text NOT NULL, source_id text NOT NULL, target_id text NOT NULL,
        PRIMARY KEY(source_system,entity,source_id), UNIQUE(source_system,entity,target_id))""")
    for name in ("users", "fish_catches", "fish_species"):
        conn.exec_driver_sql(f"""INSERT INTO r3_source_map SELECT 'gcp_pg','{name}',id,id FROM {name}
            ON CONFLICT DO NOTHING""")
        if conn.scalar(
            text(f"""select count(*) from {name} t where not exists
            (select 1 from r3_source_map where source_system='gcp_pg' and entity='{name}'
             and source_id=t.id and target_id=t.id)""")
        ):
            raise ValueError("mapping conflict")


def migrate():
    if (
        db.engine.dialect.name != "postgresql"
        or db.engine.dialect.server_version_info
        and db.engine.dialect.server_version_info[0] != 15
    ):
        raise ValueError("requires PG15")
    with db.engine.connect() as c:
        present = set(inspect(c).get_table_names())
        if "users" in present:
            fields = {x["name"] for x in inspect(c).get_columns("users")}
            if fields & {
                "deleted",
                "deleted_at",
                "active",
                "is_active",
                "status",
                "is_deleted",
                "is_disabled",
            }:
                raise ValueError("review legacy account status")
        if c.scalar(text("SHOW server_version_num"))[:2] != "15":
            raise ValueError("not PG15")
        if c.scalar(text("select count(*) from pg_foreign_server")) or c.scalar(
            text("select count(*) from pg_trigger where not tgisinternal")
        ):
            raise ValueError("foreign server or trigger")
        before = {
            t.name: c.scalar(select(func.count()).select_from(t))
            for t in tables()
            if t.name in present
        }
    db.init_db(seed_assets=False)
    with db.engine.begin() as c:
        sequences(c)
        mappings(c)
        after = counts(c)
        if any(after[k] != n for k, n in before.items()):
            raise ValueError("row counts changed")
        if c.scalar(
            text("""SELECT count(*) FROM fish_catches f LEFT JOIN users u ON u.id=f.user_id
            WHERE u.id IS NULL OR f.image_object_name IS NULL""")
        ):
            raise ValueError("unowned catch or missing key")
        if c.scalar(
            text("""SELECT count(*) FROM fish_bside_job j LEFT JOIN fish_catches f ON f.id=j.fish_record_id
            WHERE f.id IS NULL OR f.user_id<>j.user_id""")
        ):
            raise ValueError("bside ownership")
        if c.scalar(
            text("""SELECT count(*) FROM fish_species f LEFT JOIN species_catalog s
                ON f.id=s.species_key WHERE s.species_key IS NULL""")
        ):
            raise ValueError("species mapping")
        return after


def object_key(value):
    if not value:
        return None
    url = urlsplit(value)
    if not url.scheme:
        key = value
    elif url.scheme == "gs" and url.netloc == OLD_BUCKET:
        key = url.path[1:]
    elif (
        url.scheme == "https"
        and url.netloc == "storage.googleapis.com"
        and url.path.startswith("/" + OLD_BUCKET + "/")
    ):
        key = unquote(url.path.split("/", 2)[2])
    elif url.scheme == "https" and url.netloc == OLD_BUCKET + ".storage.googleapis.com":
        key = unquote(url.path[1:])
    else:
        return None
    if (
        key.partition("/")[0] not in PREFIXES
        or ".." in key.split("/")
        or any(ord(i) < 32 for i in key)
    ):
        return None
    return key


def project(name, row, target, refs, issues):
    def bind(field, prefix=None):
        raw = row[field]
        key = object_key(raw)
        if not key or prefix and not key.startswith(prefix):
            issues["unresolved_" + name] += 1
            return
        refs.add(key)
        row[field] = key

    if name == "users":
        if row["avatar_object_name"] or row["avatar_url"]:
            row["avatar_object_name"] = row["avatar_object_name"] or row["avatar_url"]
            bind("avatar_object_name", f"user_avatars/{row['id']}/")
            row["avatar_url"] = "/api/v1/me/avatar/media"
        if not re.fullmatch(
            r"\$2[aby]\$(?:0[4-9]|1[0-5])\$[./0-9A-Za-z]{53}", row["password_hash"]
        ):
            row["disabled"] = True
            issues["password_reset_required"] += 1
    if (
        name == "user_privacy_settings"
        and row["ai_model_improvement_enabled"]
        and not row["ai_model_improvement_consent_version"]
    ):
        issues["missing_consent_version"] += 1
    if name == "fish_bside_job" and row["result_object_name"]:
        bind("result_object_name", f"fish-bside/{row['user_id']}/")
    if name == "fish_catches":
        bind("image_object_name", f"user_catches/{row['user_id']}/")
        row["image_url"] = f"/api/v1/catches/{row['id']}/media"
        if row["bside_result_object_name"]:
            bind("bside_result_object_name", f"fish-bside/{row['user_id']}/")
        elif row["bside_status"] == "READY":
            issues["missing_bside"] += 1
    if name == "fish_gallery" and not row["object_name"] and object_key(row.get("url")):
        row["object_name"] = object_key(row["url"])
    if name == "fish_gallery" and row["object_name"]:
        bind("object_name", "fish-assets/")
        row["url"] = f"/api/v1/fish/gallery/{row['id']}/media"
    if name in ("fish_knowledge_asset_versions", "fish_knowledge_asset_reviews"):
        bind("object_name", "fish-assets/")
    if name in ("fish_cards", "fish_species_cover") and row["image_url"]:
        role = normalize_card_type(row.get("card_type", "COVER"))
        url = managed_knowledge_asset_url(row["species_id"], role, row["image_url"])
        row["image_url"] = url
        if url.startswith("/api/v1/fish/knowledge-media/"):
            species, kind, file = url.split("/")[-3:]
            if re.fullmatch(r"[0-9a-f]{64}\.(?:webp|jpg|png)", file):
                refs.add(f"fish_knowledge/{species}/{kind}/{file}")
            elif re.fullmatch(r"v[0-9]+\.webp", file):
                refs.add(f"fish-assets/fish-knowledge/{species}/{kind}/{file}")
            else:
                refs.add(
                    f"fish-assets/{species}/{'cover' if kind == 'cover' else 'cards'}/{file}"
                )
    for col, raw in list(row.items()):
        if (
            isinstance(raw, str)
            and (col.endswith("_uri") or col in ("url", "image_url"))
            and OLD_BUCKET in raw
        ):
            key = object_key(raw)
            if key:
                refs.add(key)
                row[col] = "gs://" + target + "/" + key
            else:
                issues["unresolved_" + name] += 1
    return row


def export(target):
    first = migrate()
    if migrate() != first:
        raise ValueError("non-idempotent migration")
    refs = set()
    issues = Counter()
    with db.engine.connect() as conn:
        for t in tables():
            for item in (
                conn.execution_options(stream_results=True)
                .execute(select(t))
                .mappings()
            ):
                row = project(t.name, dict(item), target, refs, issues)
                print(
                    json.dumps([t.name, row], default=lambda value: value.isoformat())
                )
    print(
        json.dumps(
            [
                "summary",
                dict(
                    version=VERSION,
                    counts=first,
                    refs=sorted(refs),
                    issues=issues,
                    tencent="BLOCKED: no verified incremental source, no merge",
                ),
            ]
        )
    )


def load(engine, file, plan_hash, expected):
    """One transaction on an exclusively provisioned database. Never reimport on retry."""
    known = {t.name: t for t in tables()}
    with engine.begin() as conn:
        conn.exec_driver_sql("SELECT pg_advisory_xact_lock(32001)")
        if inspect(conn).has_table("r3_import"):
            if conn.scalar(text("select digest from r3_import")) == plan_hash:
                return
            raise ValueError("import identity mismatch")
        if inspect(conn).get_table_names():
            raise ValueError("not an empty database")
        db.Base.metadata.create_all(
            conn,
            tables=[
                *known.values(),
                *(db.Base.metadata.tables[name] for name in WRITE_TARGETS),
            ],
        )
        with file.open() as stream:
            for line in stream:
                name, row = json.loads(line)
                if name == "summary":
                    continue
                t = known[name]
                for col in t.columns:
                    if isinstance(col.type, DateTime) and row[col.name]:
                        row[col.name] = datetime.fromisoformat(row[col.name])
                conn.execute(t.insert(), row)
        if counts(conn) != expected:
            raise ValueError("reconciliation failed")
        sequences(conn)
        mappings(conn)
        conn.exec_driver_sql(
            "CREATE TABLE r3_import(digest text PRIMARY KEY, migrated timestamptz DEFAULT now())"
        )
        conn.execute(
            text("INSERT INTO r3_import(digest) VALUES (:d)"), {"d": plan_hash}
        )


if __name__ == "__main__":
    import sys

    export(sys.argv[1])
