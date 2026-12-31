import sys, json
from google.oauth2.credentials import Credentials
from google.cloud.sql.connector import Connector, IPTypes

d = json.load(sys.stdin)
with Connector(
    credentials=Credentials(d["access"]), refresh_strategy="LAZY"
) as connector:
    conn = connector.connect(
        "project-9ed80efd-dc7c-4960-b6b:asia-east1:yujian-r3",
        "pg8000",
        user="r3_migration",
        password=d["migration"],
        db="yujian_r3",
        ip_type=IPTypes.PRIVATE,
    )
    try:
        c = conn.cursor()
        if d.get("password"):
            from permissions import grant

            grant(c, d["password"])
            conn.commit()
            print("grants verified")
            sys.exit(0)
        c.execute("set transaction read only")
        c.execute(
            """select table_name,string_agg(column_name||case when is_nullable='NO' and column_default is null then '*' else '' end,',' order by ordinal_position) from information_schema.columns where table_schema='public' and table_name in ('fish_knowledge_asset_versions','fish_cards','fish_knowledge_asset_reviews','fish_asset_import_batches','fish_knowledge_publication_audits') group by table_name"""
        )
        for t, cols in c.fetchall():
            print(t, cols)
        c.execute(
            "select current_user,has_database_privilege(current_database(),'CREATE'),has_schema_privilege('public','CREATE')"
        )
        print(c.fetchone())
        c.execute(
            "select card_type,length(title),length(description),asset_version_id from fish_cards where species_id='grass_carp' and status='ACTIVE'"
        )
        print(c.fetchall())
        c.execute(
            "select tablename,indexdef from pg_indexes where tablename in ('fish_knowledge_asset_versions','fish_cards') and indexdef like '%UNIQUE%'"
        )
        for row in c.fetchall():
            print(row[1])
    finally:
        conn.close()
