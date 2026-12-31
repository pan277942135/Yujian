-- Explicit AC lab migration, outside the startup schema path. Apply inside a transaction.
CREATE SCHEMA IF NOT EXISTS ac;
CREATE TABLE IF NOT EXISTS ac.version (
    singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
    version integer NOT NULL CHECK(version=1)
);
INSERT INTO ac.version(version) VALUES(1) ON CONFLICT DO NOTHING;

-- The existing user/client id index can be partial. It cannot back this owner FK.
CREATE UNIQUE INDEX IF NOT EXISTS ac_catch_owner ON public.fish_catches(user_id,id);
CREATE TABLE IF NOT EXISTS ac.archive (
    owner varchar(36) PRIMARY KEY REFERENCES public.users(id),
    epoch text UNIQUE NOT NULL DEFAULT gen_random_uuid()::text,
    generation text NOT NULL DEFAULT gen_random_uuid()::text,
    head bigint NOT NULL DEFAULT 0,
    computed bigint NOT NULL DEFAULT 0 CHECK(computed BETWEEN 0 AND head),
    result_seq bigint NOT NULL DEFAULT 0,
    first_day date,
    profile_revision bigint NOT NULL DEFAULT 0,
    representative jsonb,
    privacy_seq bigint NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS ac.fact (
    owner varchar(36) REFERENCES ac.archive(owner),
    id varchar(36),
    revision bigint NOT NULL CHECK(revision>0),
    first_seq bigint NOT NULL,
    last_seq bigint NOT NULL CHECK(last_seq>=first_seq),
    data jsonb NOT NULL,
    species text GENERATED ALWAYS AS (data->>'species') STORED,
    local_day text GENERATED ALWAYS AS (data->>'local_day') STORED,
    active boolean GENERATED ALWAYS AS ((data->>'active')::boolean) STORED NOT NULL,
    cm numeric(14,6) GENERATED ALWAYS AS ((data->>'cm')::numeric) STORED CHECK(cm>0 AND cm<=1000),
    g numeric(14,6) GENERATED ALWAYS AS ((data->>'g')::numeric) STORED CHECK(g>0 AND g<=1000000),
    PRIMARY KEY(owner,id),
    FOREIGN KEY(owner,id) REFERENCES public.fish_catches(user_id,id),
    CHECK(data->>'id'=id)
);
CREATE INDEX IF NOT EXISTS ac_species_day ON ac.fact(owner,species,local_day,id) WHERE active;
CREATE INDEX IF NOT EXISTS ac_day ON ac.fact(owner,local_day,id) WHERE active;
CREATE INDEX IF NOT EXISTS ac_last ON ac.fact(owner,last_seq,id);
CREATE INDEX IF NOT EXISTS ac_water ON ac.fact(owner,(data->>'water'),species) WHERE active;
CREATE INDEX IF NOT EXISTS ac_city ON ac.fact(owner,(data->>'city'),species) WHERE active;
CREATE TABLE IF NOT EXISTS ac.identity (
    owner varchar(36), namespace text, source text, id varchar(36) NOT NULL,
    PRIMARY KEY(owner,namespace,source),
    FOREIGN KEY(owner,id) REFERENCES ac.fact(owner,id)
);
CREATE TABLE IF NOT EXISTS ac.guest (
    archive_id text, source text, owner varchar(36) NOT NULL REFERENCES ac.archive(owner),
    import_id text NOT NULL, id varchar(36), verified_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(archive_id,source),
    UNIQUE(owner,import_id,source),
    FOREIGN KEY(owner,id) REFERENCES ac.fact(owner,id)
);

-- Only INSERT is used for changes. The archive watermarks double as the outbox.
CREATE TABLE IF NOT EXISTS ac.change (
    owner varchar(36) REFERENCES ac.archive(owner), seq bigint, kind text NOT NULL,
    id varchar(36), op_id text, digest text NOT NULL, delta jsonb NOT NULL,
    group_id text NOT NULL DEFAULT gen_random_uuid()::text,
    actor text, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(owner,seq), UNIQUE(owner,group_id), UNIQUE(owner,op_id),
    FOREIGN KEY(owner,id) REFERENCES ac.fact(owner,id)
);
CREATE INDEX IF NOT EXISTS ac_change_id ON ac.change(owner,id,seq);
CREATE TABLE IF NOT EXISTS ac.generation (
    owner varchar(36) REFERENCES ac.archive(owner), generation text, version text NOT NULL,
    snapshot_seq bigint NOT NULL, applied bigint NOT NULL DEFAULT 0,
    state jsonb NOT NULL DEFAULT '{}', status text NOT NULL,
    PRIMARY KEY(owner,generation)
);
CREATE UNIQUE INDEX IF NOT EXISTS ac_one_shadow ON ac.generation(owner) WHERE status='BUILDING';
CREATE TABLE IF NOT EXISTS ac.event (
    owner varchar(36), generation text, event_id text, family text NOT NULL, scope jsonb NOT NULL,
    occurrence jsonb NOT NULL, id varchar(36), revision bigint NOT NULL, data jsonb NOT NULL,
    PRIMARY KEY(owner,generation,event_id), UNIQUE(owner,generation,family,scope,occurrence),
    FOREIGN KEY(owner,generation) REFERENCES ac.generation(owner,generation),
    FOREIGN KEY(owner,id) REFERENCES ac.fact(owner,id)
);
CREATE TABLE IF NOT EXISTS ac.evidence (
    owner varchar(36), generation text, event_id text, ordinal int, id varchar(36) NOT NULL,
    revision bigint NOT NULL, role text NOT NULL,
    PRIMARY KEY(owner,generation,event_id,ordinal),
    FOREIGN KEY(owner,generation,event_id) REFERENCES ac.event(owner,generation,event_id),
    FOREIGN KEY(owner,id) REFERENCES ac.fact(owner,id)
);
CREATE INDEX IF NOT EXISTS ac_sources ON ac.evidence(owner,generation,id);
CREATE TABLE IF NOT EXISTS ac.delivery (
    owner varchar(36), group_id text, presentation jsonb NOT NULL,
    claimed_at timestamptz, seen_at timestamptz, consumption_id text,
    PRIMARY KEY(owner,group_id), UNIQUE(owner,consumption_id),
    FOREIGN KEY(owner,group_id) REFERENCES ac.change(owner,group_id)
);
CREATE TABLE IF NOT EXISTS ac.result (
    owner varchar(36), generation text, result_seq bigint, source_seq bigint NOT NULL,
    records jsonb NOT NULL, PRIMARY KEY(owner,result_seq),
    FOREIGN KEY(owner,generation) REFERENCES ac.generation(owner,generation)
);
CREATE TABLE IF NOT EXISTS ac.cursor (
    owner varchar(36), generation text, token text DEFAULT gen_random_uuid()::text,
    result_seq bigint NOT NULL, privacy_seq bigint NOT NULL,
    expires timestamptz NOT NULL DEFAULT now()+interval '1 day', snapshot jsonb,
    PRIMARY KEY(owner,token), FOREIGN KEY(owner,generation) REFERENCES ac.generation(owner,generation)
);
