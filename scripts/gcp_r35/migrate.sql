-- Run only in the isolated PostgreSQL database.
CREATE SCHEMA IF NOT EXISTS r35;
CREATE TABLE IF NOT EXISTS r35.asset (
 key text PRIMARY KEY, meta jsonb NOT NULL, rev int NOT NULL DEFAULT 0,
 live int NOT NULL DEFAULT 0, draft int);
CREATE TABLE IF NOT EXISTS r35.version (
 key text REFERENCES r35.asset, n int, content bytea, details jsonb NOT NULL,
 PRIMARY KEY(key,n));
CREATE TABLE IF NOT EXISTS r35.event (
 seq bigserial PRIMARY KEY, request uuid UNIQUE NOT NULL, digest text NOT NULL,
 key text REFERENCES r35.asset, actor text NOT NULL, action text NOT NULL,
 reason text NOT NULL, before int NOT NULL, after int NOT NULL, rev int NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now());
DO $$
BEGIN
 IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='r35_lab') THEN
 CREATE ROLE r35_lab LOGIN NOINHERIT;
 END IF;
END $$;
ALTER ROLE r35_lab LOGIN;
GRANT USAGE ON SCHEMA r35 TO r35_lab;
GRANT SELECT ON ALL TABLES IN SCHEMA r35 TO r35_lab;
GRANT UPDATE(rev,live,draft) ON r35.asset TO r35_lab;
GRANT INSERT ON r35.version,r35.event TO r35_lab;
GRANT USAGE ON SEQUENCE r35.event_seq_seq TO r35_lab;
CREATE TABLE IF NOT EXISTS r35.lab_identity (
 id text PRIMARY KEY CHECK (id ~ '^u[0-9]+$'), disabled boolean NOT NULL DEFAULT false,
 epoch bigint NOT NULL DEFAULT 0);
GRANT SELECT, UPDATE(disabled,epoch) ON r35.lab_identity TO r35_lab;
