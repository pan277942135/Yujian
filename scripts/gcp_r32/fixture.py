"""Synthetic integration harness. Run only inside the isolated PG15 test container network."""

import os, sys

sys.path.insert(0, "/srv")
import reader, uvicorn
from sqlalchemy import create_engine

engine = create_engine("postgresql+pg8000://postgres@127.0.0.1/yujian_r3")
with engine.begin() as c:
    assert c.exec_driver_sql("show server_version").scalar().startswith("15.")
    for sql in """
create table users(id text primary key,nickname text,disabled boolean,created_at timestamptz,avatar_object_name text);
insert into users select i::text,'示例'||i,false,now(),null from generate_series(1,25)i;
create table user_privacy_settings(user_id text,ai_model_improvement_enabled boolean);
create table fish_catches(id text,user_id text,species_id text,species_name text,length_cm float,weight_kg float,captured_at timestamptz,bside_status text,image_object_name text,bside_result_object_name text,deleted_at timestamptz);
insert into fish_catches values ('1','1','carp','鲤鱼',22,1,'2026-12-31 00:00+08','NONE','user_catches/1/test.jpg',null,null),('2','1','carp','鲤鱼',20,1,now(),'NONE',null,null,now());
create table species_catalog(species_key text,catalog_order int);
create table fish_species(id text,name_cn text,status text);
insert into fish_species values('carp','鲤鱼','ACTIVE');
insert into species_catalog values('carp',1);
create table fish_cards(id int,species_id text,card_type text,status text,asset_version_id int,image_url text,description text);
insert into fish_cards values(1,'carp','HERO','ACTIVE',1,'image',null);
create table fish_knowledge_asset_versions(id int,species_id text,asset_role text,version int,status text,object_name text,image_url text,asset_type text,metadata_json text);
create table fish_knowledge_asset_reviews(id int,version_id int,visual_qa_result text,content_qa_result text);
insert into fish_knowledge_asset_versions values(1,'carp','HERO',1,'ACTIVE','fish-assets/carp/test.jpg','image','HERO',null);
""".strip().rstrip(";").split(";"):
        c.exec_driver_sql(sql)
from grants import provision

with engine.connect() as admin:
    provision(admin.connection.driver_connection, "x" * 44, True)
reader.db = lambda: pool
pool = create_engine(
    "postgresql+pg8000://r32_reader@127.0.0.1/yujian_r3", pool_size=2, max_overflow=0
)
os.environ.update(
    OWNER="demo@example.invalid", OWNER_SUB="demo", K_REVISION="本地合成测试"
)
assert reader.health()["ready"]
assert reader.overview()["catches"] == 1
assert reader.user("1")["consent"] is None
assert len(reader.detail("carp")["slots"]) == 6
assert reader.users("示例", "enabled", 20, 20)["items"][0]["nickname"] == "示••"
assert reader.users("' OR true --", "", 0, 20)["items"] == []
assert (
    len(
        reader.catches(
            "1", "carp", reader.date(2026, 12, 31), reader.date(2026, 12, 31), 0, 20
        )["items"]
    )
    == 1
)
assert not reader.valid("avatar", "user_avatars/2/x", "1")
for key in [
    "https://example.invalid",
    "fish-assets/../a",
    "gs://other/a",
    "fish-assets/%2F",
]:
    assert not reader.valid("asset", key, "")
print("fixture assertions passed")


class FakeBucket:
    def blob(self, key):
        return self

    def exists(self, **kw):
        return False


reader.bucket = lambda: FakeBucket()
reader.identity = lambda req: req.headers.get("x-fixture") == "yes"
uvicorn.run(reader.app, host="127.0.0.1", port=8322, access_log=False)
