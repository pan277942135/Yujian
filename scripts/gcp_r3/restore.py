"""Restore only in short-lived, disconnected containers. No host mounts or cloud credentials."""

import gzip
import json
import re
import secrets
import shutil
import subprocess
import time

PG = "postgres:15-bookworm@sha256:d779f60c7ab018259d986f11f14f5ab741e76f94d2d8781019d1b946bb4bd4f7"
RISK = re.compile(
    rb"\b(?:create\s+(?:or\s+replace\s+)?(?:role|user|server|extension|trigger|function|procedure|database|foreign|subscription|event|language)|alter\s+(?:role|user|system)|security\s+definer|program\s+'|dblink|lo_import|lo_export|pg_read_file|pg_write_file|do\s+\$)\b",
    re.I,
)


def execute(args, *, source=None, output=None, timeout=1800):
    result = subprocess.run(
        args,
        stdin=source or subprocess.DEVNULL,
        stdout=output or subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
    )
    if result.returncode:
        raise RuntimeError(f"command failed: {args[0]} {args[1]}")
    return result.stdout


def expand(source, raw):
    with open(source, "rb") as f:
        compressed = f.read(2) == b"\x1f\x8b"
    with (gzip.open if compressed else open)(source, "rb") as f, raw.open("wb") as out:
        while chunk := f.read(4 * 1024 * 1024):
            if shutil.disk_usage(raw.parent).free < 1024**3:
                raise ValueError("insufficient disk")
            out.write(chunk)
    with raw.open("rb") as f:
        head = f.read(2048)
        if head.startswith(b"PGDMP"):
            return "custom"
        if b"\0" in head or not re.search(
            rb"PostgreSQL|CREATE TABLE|^SET ", head, re.M
        ):
            raise ValueError("not SQL")
    audit(raw)
    normalize_ownership(raw)
    return "plain"


def normalize_ownership(raw):
    """Drop dump-generated grants/owners only on the working copy, preserving COPY payloads."""
    tmp = raw.with_suffix(".normalized")
    owner = re.compile(
        rb'^ALTER (?:TABLE|SEQUENCE|SCHEMA|TYPE|VIEW) [a-zA-Z0-9_."]+ OWNER TO [a-zA-Z0-9_."@-]+;$'
    )
    grants = re.compile(rb'^(?:GRANT|REVOKE) [a-zA-Z0-9_., "@-]+;$')
    copying = False
    with raw.open("rb") as source, tmp.open("wb") as dest:
        for line in source:
            statement = line.strip()
            if not copying and (
                owner.fullmatch(statement) or grants.fullmatch(statement)
            ):
                continue
            dest.write(line)
            if statement == b"\\.":
                copying = False
            elif not copying and re.search(rb"^COPY .* FROM stdin;", line, re.I):
                copying = True
    tmp.replace(raw)


def audit(raw):
    with raw.open("rb") as f:
        copying = False
        for line in f:
            if copying:
                if line.strip() == b"\\.":
                    copying = False
                continue
            if line.lstrip().startswith(b"--"):
                continue
            if RISK.search(line) or (
                line.lstrip().startswith(b"\\")
                and not re.fullmatch(rb"\\(?:un)?restrict [a-zA-Z0-9]+", line.strip())
            ):
                raise ValueError("SQL requires review")
            if re.search(rb"^COPY .* FROM stdin;", line, re.I):
                copying = True
        if copying:
            raise ValueError("truncated COPY")


def restore(folder, source, image, target):
    raw = folder / "source.raw"
    fmt = expand(source, raw)
    name = "r3-" + secrets.token_hex(8)
    sock = name + "-sock"
    volume = ["-v", sock + ":/var/run/postgresql"]
    common = [
        "docker",
        "run",
        "--network",
        "none",
        "--log-driver=none",
        "--security-opt=no-new-privileges",
        "--pids-limit=128",
        *volume,
    ]
    execute(["docker", "volume", "create", sock])
    try:
        execute(
            [
                *common,
                "-d",
                "--name",
                name,
                "-e",
                "POSTGRES_HOST_AUTH_METHOD=trust",
                PG,
                "-c",
                "listen_addresses=",
                "-c",
                "timezone=UTC",
            ]
        )

        def pg(*args, **kw):
            return execute(
                ["docker", "exec", "-i", "-u", "postgres", name, *args], **kw
            )

        for i in range(60):
            if (
                pg(
                    "sh",
                    "-c",
                    "test -f /var/lib/postgresql/data/postmaster.pid && pg_isready -q -U postgres && echo ok || true",
                ).strip()
                == b"ok"
            ):
                if pg("cat", "/proc/1/comm").strip() == b"postgres":
                    break
            time.sleep(1)
        else:
            raise TimeoutError("postgres")
        pg(
            "createuser",
            "-U",
            "postgres",
            "--no-superuser",
            "--no-createdb",
            "--no-createrole",
            "r3_owner",
        )
        for database in ("empty", "history"):
            pg("createdb", "-U", "postgres", "-O", "r3_owner", database)
            if database == "history":
                with raw.open("rb") as f:
                    if fmt == "custom":
                        sql = folder / "custom.sql"
                        with sql.open("wb") as out:
                            pg(
                                "pg_restore",
                                "--no-owner",
                                "--no-acl",
                                "--exit-on-error",
                                "-f",
                                "-",
                                source=f,
                                output=out,
                            )
                        audit(sql)
                        f.seek(0)
                        pg(
                            "pg_restore",
                            "--exit-on-error",
                            "--no-owner",
                            "--no-acl",
                            "-U",
                            "r3_owner",
                            "-d",
                            database,
                            source=f,
                        )
                    else:
                        pg(
                            "psql",
                            "-X",
                            "-v",
                            "ON_ERROR_STOP=1",
                            "-U",
                            "r3_owner",
                            "-d",
                            database,
                            source=f,
                        )
            path = folder / (database + ".jsonl")
            with path.open("wb") as out:
                execute(
                    [
                        *common,
                        "--rm",
                        "--read-only",
                        "--cap-drop=ALL",
                        "-e",
                        "REGISTRY_DB_URL=postgresql+psycopg://r3_owner@/"
                        + database
                        + "?host=/var/run/postgresql",
                        image,
                        "python",
                        "-m",
                        "scripts.gcp_r3.data",
                        target,
                    ],
                    output=out,
                )
        with path.open() as f:
            last = None
            for line in f:
                last = line
        label, report = json.loads(last)
        if label != "summary":
            raise ValueError("incomplete export")
        report["format"] = fmt
        return report
    finally:
        subprocess.run(["docker", "rm", "-fv", name], capture_output=True, timeout=90)
        subprocess.run(
            ["docker", "volume", "rm", sock], capture_output=True, timeout=90
        )
        raw.unlink(missing_ok=True)
        (folder / "custom.sql").unlink(missing_ok=True)
