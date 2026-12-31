import re


def grant(c, password):
    if not re.fullmatch(r"[A-Za-z0-9_-]{40,80}", password):
        raise ValueError()
    c.execute("select pg_advisory_xact_lock(330033)")
    c.execute("select 1 from pg_roles where rolname='r33_writer'")
    if c.fetchone():
        c.execute(
            "select 1 from pg_roles where rolname='r33_writer' and not rolsuper and not rolinherit and not rolcreatedb and not rolcreaterole and not rolbypassrls and rolconnlimit=2 and not exists(select 1 from pg_auth_members where member=pg_roles.oid)"
        )
        if not c.fetchone():
            raise ValueError("role conflict")
        return
    c.execute(
        "create role r33_writer login noinherit connection limit 2 password '"
        + password
        + "'"
    )
    c.execute("alter role r33_writer set statement_timeout='60s'")
    c.execute("alter role r33_writer set lock_timeout='4s'")
    c.execute("grant connect on database yujian_r3 to r33_writer")
    c.execute("create schema r33")
    c.execute("grant usage on schema public,r33 to r33_writer")
    c.execute(
        "create table r33.events(seq bigserial primary key,id text unique not null,slot text not null,payload text not null,created_at timestamptz default now())"
    )
    c.execute(
        "create table r33.readback(id text primary key references r33.events(id),result text not null,created_at timestamptz default now())"
    )
    c.execute("grant select,insert on r33.events,r33.readback to r33_writer")
    c.execute("grant usage on sequence r33.events_seq_seq to r33_writer")
    c.execute("grant select(id,status) on fish_species to r33_writer")
    c.execute("grant select(species_key) on species_catalog to r33_writer")
    for table, columns in {
        "fish_cards": "species_id,card_type,title,image_url,description,sort_order,status,asset_version_id,content_revision,created_at,updated_at",
        "fish_knowledge_asset_versions": "species_id,asset_type,asset_role,version,object_name,image_url,status,sha256,metadata_json,batch_id,created_at,updated_at",
        "fish_asset_import_batches": "batch_id,source_gcs_uri,status,created_by,created_at,updated_at,total_files,recognized_files,valid_files,warning_files,failed_files,species_count,error_summary,result_json,warnings_acknowledged",
        "fish_knowledge_asset_reviews": "batch_id,species_id,asset_role,version_id,source_filename,source_sha256,derived_media_sha256,object_name,object_generation,validation_result,validation_warnings_json,visual_qa_result,content_qa_result,review_note,reviewer,visual_qa_note,visual_qa_reviewer,visual_qa_reviewed_at,content_qa_note,content_qa_reviewer,content_qa_reviewed_at,binding_id,binding_status,binding_image_url,cms_content_sha256,asset_status,reviewed_at,frozen_at,created_at",
        "fish_knowledge_publication_audits": "species_id,asset_role,asset_version_id,card_id,previous_version_id,previous_card_id,publication_status,validation_json,actor,created_at",
    }.items():
        c.execute(f"grant insert({columns}),select(id) on public.{table} to r33_writer")
        if table in ("fish_cards", "fish_knowledge_asset_versions"):
            c.execute(
                f"grant select({columns}),update(status,updated_at) on public.{table} to r33_writer"
            )
        c.execute(f"select pg_get_serial_sequence('public.{table}','id')")
        seq = c.fetchone()[0]
        if not seq or not re.fullmatch(r"public[.]fish_[a-z_]+", seq):
            raise ValueError("sequence")
        c.execute(f"grant usage on sequence {seq} to r33_writer")
    c.execute(
        "select has_any_column_privilege('r33_writer','users','SELECT,INSERT,UPDATE') or has_table_privilege('r33_writer','users','DELETE')"
    )
    if c.fetchone()[0]:
        raise ValueError("unexpected access")
