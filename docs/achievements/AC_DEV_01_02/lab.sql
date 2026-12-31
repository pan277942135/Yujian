-- Disposable PG15 contract probe only. This file is never a deploy migration.
ALTER TABLE fish_catches ADD COLUMN IF NOT EXISTS deleted_at timestamptz;
CREATE UNIQUE INDEX IF NOT EXISTS ac_lab_fk ON fish_catches(user_id,id);
CREATE SCHEMA IF NOT EXISTS ac_lab;
SET search_path TO ac_lab,public;
CREATE TABLE IF NOT EXISTS rules(code text primary key, spec jsonb not null);
CREATE TABLE IF NOT EXISTS art(asset text primary key, spec jsonb not null);
CREATE TABLE IF NOT EXISTS archive(
 owner varchar(36) primary key references users(id), head bigint not null default 0, done bigint not null default 0,
 check(done between 0 and head));
CREATE TABLE IF NOT EXISTS changes(
 owner varchar(36) references archive(owner), seq bigint not null, op text not null, catch_id varchar(36) not null,
 primary key(owner,seq),unique(owner,op), foreign key(owner,catch_id) references fish_catches(user_id,id));
CREATE TABLE IF NOT EXISTS events(
 owner varchar(36) not null,id text not null,code text not null references rules(code),scope text not null,
 occurrence text not null,active boolean not null default true,seq bigint not null,
 primary key(owner,id),unique(owner,code,scope,occurrence),foreign key(owner,seq) references changes(owner,seq));
CREATE TABLE IF NOT EXISTS slots(
 owner varchar(36) references archive(owner),slot text not null,primary key(owner,slot));
CREATE TABLE IF NOT EXISTS variants(
 owner varchar(36),slot text,asset text references art(asset),primary key(owner,slot,asset),
 foreign key(owner,slot) references slots(owner,slot));
CREATE TABLE IF NOT EXISTS delivery(
 owner varchar(36),seq bigint, state text not null check(state in ('READY','SILENT','CLAIMED')), device text,
 primary key(owner,seq),foreign key(owner,seq) references changes(owner,seq));
