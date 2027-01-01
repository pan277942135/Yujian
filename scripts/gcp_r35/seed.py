"""Executed only by the Docker lab, after the original R33 fixture assertions."""

import csv
from pathlib import Path
import library35

lab = Path("/lab")
with admin.begin() as connection:
    cur = connection.connection.driver_connection.cursor()
    for migration in ("migrate", "migrate", "disable", "migrate"):
        cur.execute((lab / (migration + ".sql")).read_text())
    cur.execute("update fish_species set status='INACTIVE'")
    cur.execute("alter table fish_species add name_cn text")
    cur.execute("alter table species_catalog add catalog_order serial")
    for m in csv.DictReader(open("/assets.csv")):
        key = m["key"]
        content = None
        details = dict(speed=1, tail=1, dependency=0)
        if m["kind"] != "swim":
            path = ("badge/" if m["kind"] == "badge" else "") + key + ".webp"
            content = (Path("/preview") / path).read_bytes()
            assert sha(content) == m["demo_sha256"]
            with Image.open(io.BytesIO(content)) as im:
                details = dict(
                    source="preview_only",
                    width=im.width,
                    height=im.height,
                    sha=sha(content),
                )
        if m["kind"] == "still":
            cur.execute(
                "insert into fish_species values(%s,'ACTIVE',%s)",
                (m["species"], m["name"]),
            )
            cur.execute(
                "insert into species_catalog(species_key) values(%s)", (m["species"],)
            )
        cur.execute(
            "insert into r35.asset(key,meta) values(%s,%s)", (key, json.dumps(m))
        )
        cur.execute(
            "insert into r35.version values(%s,0,%s,%s)",
            (key, content, json.dumps(details)),
        )
    for m in csv.DictReader(open("/slots.csv")):
        sid, role, state = m["species"], m["role"], m["r015_state"]
        if state == "NO_BIND":
            continue
        name = "v1.webp" if state == "CONFLICT" else role.lower() + ".webp"
        url = f"/api/v1/fish/knowledge-media/{sid}/{role.lower()}/{name}"
        obj = web.reader.legacy_key(url, sid)
        if state == "READ" or state == "CONFLICT":
            store[obj] = Path(f"/preview/guide/{sid}/{role}.webp").read_bytes()
        if state in ("CONFLICT", "AMBIGUOUS") or role == "COVER_HERO":
            cur.execute(
                """insert into fish_knowledge_asset_versions(species_id,asset_role,image_url,status,object_name,version)
                         values(%s,%s,%s,%s,%s,1)""",
                (
                    sid,
                    role,
                    url,
                    "ACTIVE" if state == "AMBIGUOUS" or role == "COVER_HERO" else "OLD",
                    obj,
                ),
            )
        if role != "COVER_HERO":
            cur.execute(
                """insert into fish_cards(species_id,card_type,title,image_url,description,sort_order,status,content_revision)
                     values(%s,%s,%s,%s,'隔离原文案',1,'ACTIVE',1)""",
                (sid, role, m["name"], url),
            )
    cur.execute("alter table users alter column id drop default")
    cur.execute("alter table users alter column id type text")
    cur.execute(
        "alter table users add nickname text, add disabled boolean, add created_at timestamptz, add avatar_object_name text"
    )
    cur.execute(
        "create table user_privacy_settings(user_id text,ai_model_improvement_enabled boolean)"
    )
    cur.execute("""create table fish_catches(id text,user_id text,species_id text,species_name text,length_cm numeric,
                weight_kg numeric,captured_at timestamptz,bside_status text,image_object_name text,bside_result_object_name text,deleted_at timestamptz)""")
    cur.execute(
        "insert into users select 'u'||i,'测试'||i,false,now()-i*interval '1 day',null from generate_series(1,24)i"
    )
    cur.execute("""insert into fish_catches select 'f'||i,'u'||(1+i%7),'bighead_carp','鳙鱼',i,0.5,
                now()-i*interval '1 day','PENDING',null,null,case when i=30 then now() end from generate_series(1,30)i""")
    cur.execute("update users set nickname='=合成' where id='u2'")
    cur.execute("update fish_catches set species_name=%s where id='f7'", ('=合成,"甲"\n第二行',))
    cur.execute("insert into r35.lab_identity(id) select id from users")
    cur.execute("alter table users rename to lab_user")
    cur.execute("""create view users as select u.id,u.nickname,u.created_at,u.avatar_object_name,i.disabled
                  from lab_user u join r35.lab_identity i using(id)""")
    cur.execute(
        "create view r35.visible_catch as select id from fish_catches where deleted_at is null"
    )
    cur.execute("grant select on r35.visible_catch to r35_lab")
    for kind, table in [
        ("user", "users"),
        ("catch", "fish_catches where deleted_at is null"),
    ]:
        cur.execute("select id from " + table)
        for (identifier,) in cur.fetchall():
            key = kind + "/" + identifier
            cur.execute(
                "insert into r35.asset(key,meta) values(%s,%s)",
                (key, json.dumps(dict(kind=kind, authority="synthetic"))),
            )
            cur.execute(
                "insert into r35.version values(%s,0,null,%s)",
                (key, json.dumps(dict(note="", flag=False))),
            )
library35.engine = create_engine("postgresql+pg8000://r35_lab@127.0.0.1/yujian_r3")
web.reader.db = lambda: admin
web.reader.bucket = lambda: bucket
sys.path.insert(0, "/lab")
import probes

probes.run(admin, web, library35, png, call)
