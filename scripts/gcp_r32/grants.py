"""One-time provisioning process. Never copied into the reader image."""

import json, re, sys
from google.cloud.sql.connector import Connector, IPTypes
from google.oauth2.credentials import Credentials

columns = {
    "users": "id,nickname,disabled,created_at,avatar_object_name",
    "user_privacy_settings": "user_id,ai_model_improvement_enabled",
    "fish_catches": "id,user_id,species_id,species_name,length_cm,weight_kg,captured_at,bside_status,image_object_name,bside_result_object_name,deleted_at",
    "fish_cards": "id,species_id,card_type,status,asset_version_id,image_url",
    "fish_species": "id,name_cn,status",
    "species_catalog": "species_key,catalog_order",
    "fish_knowledge_asset_versions": "id,species_id,asset_role,version,status,object_name,image_url,asset_type",
    "fish_knowledge_asset_reviews": "id,version_id,visual_qa_result,content_qa_result",
}


def provision(conn, pw, create):
    if not re.fullmatch("[a-zA-Z0-9_-]{40,80}", pw):
        raise ValueError()
    cur = conn.cursor()
    cur.execute("select pg_advisory_xact_lock(328232)")
    cur.execute("select 1 from pg_roles where rolname='r32_reader'")
    if not cur.fetchone():
        if not create:
            raise ValueError("missing reader")
        cur.execute(
            "create role r32_reader login noinherit connection limit 2 password '"
            + pw
            + "'"
        )
        cur.execute("grant connect on database yujian_r3 to r32_reader")
        cur.execute("grant usage on schema public to r32_reader")
        cur.execute("alter role r32_reader set default_transaction_read_only=on")
        cur.execute("alter role r32_reader set statement_timeout='4s'")
    if create:
        for table, fields in columns.items():
            cur.execute(f"grant select ({fields}) on public.{table} to r32_reader")
    cur.execute("""select 1 from pg_roles where rolname='r32_reader' and
    (rolsuper or rolinherit or rolcreatedb or rolcreaterole or rolreplication or rolbypassrls
    or not rolcanlogin or rolconnlimit<>2 or not coalesce('default_transaction_read_only=on'=any(rolconfig),false)
    or exists(select 1 from pg_auth_members where member=pg_roles.oid))""")
    if cur.fetchone():
        raise ValueError("role")
    cur.execute("""select 1 from pg_class c join pg_namespace n on n.oid=c.relnamespace
      where n.nspname not like 'pg_%' and n.nspname<>'information_schema' and
      ((relkind='S' and has_sequence_privilege('r32_reader',c.oid,'SELECT,UPDATE,USAGE'))
      or (relkind in ('r','p','v','m','f') and (has_table_privilege('r32_reader',c.oid,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
      or has_any_column_privilege('r32_reader',c.oid,'INSERT,UPDATE,REFERENCES'))))""")
    if cur.fetchone():
        raise ValueError("effective write or sequence grant")
    cur.execute(
        """select n.nspname,c.relname,a.attname from pg_class c join pg_namespace n on n.oid=c.relnamespace
    join pg_attribute a on a.attrelid=c.oid where a.attnum>0 and not a.attisdropped and c.relkind in ('r','p','v','m','f')
    and n.nspname not like 'pg_%' and n.nspname<>'information_schema' and has_column_privilege('r32_reader',c.oid,a.attnum,'SELECT')"""
    )
    if {tuple(r) for r in cur.fetchall()} != {
        ("public", t, f) for t, fs in columns.items() for f in fs.split(",")
    }:
        raise ValueError("effective columns")
    cur.execute(
        "select has_schema_privilege('r32_reader','public','CREATE') or has_database_privilege('r32_reader',current_database(),'CREATE')"
    )
    if cur.fetchone()[0]:
        raise ValueError("create privilege")
    cur.execute("alter role r32_reader set idle_session_timeout='60s'")
    conn.commit()


if __name__ == "__main__":
    try:
        d = json.load(sys.stdin)
        with Connector(
            credentials=Credentials(d["access"]), refresh_strategy="LAZY"
        ) as c:

            def connect(user, pw):
                return c.connect(
                    d["instance"],
                    "pg8000",
                    user=user,
                    password=pw,
                    db="yujian_r3",
                    ip_type=IPTypes.PRIVATE,
                )

            conn = connect("r3_migration", d["migration"])
            try:
                provision(conn, d["pw"], d["create"])
                if d.get("release_idle"):
                    cur = conn.cursor()
                    cur.execute(
                        """select pg_terminate_backend(pid) from pg_stat_activity
                    where datname=current_database() and usename='r32_reader'
                    and backend_type='client backend' and state='idle' and xact_start is null
                    and state_change<now()-interval '60 seconds'"""
                    )
                    cur.fetchall()
                    conn.commit()
            finally:
                conn.close()
            conn = connect("r32_reader", d["pw"])
            conn.close()
    except Exception as e:
        code = e.args[0].get("C", "") if e.args and isinstance(e.args[0], dict) else ""
        sys.exit(
            type(e).__name__
            + " "
            + code
            + (
                " " + str(e)
                if type(e) == ValueError
                and str(e)
                in [
                    "role",
                    "effective write or sequence grant",
                    "effective columns",
                    "create privilege",
                ]
                else ""
            )
        )
