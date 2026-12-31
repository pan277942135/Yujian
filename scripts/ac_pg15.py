"""Run AC integration tests on a new disposable PG15 with only lo in its net namespace."""

import os
import secrets
import socket
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    if not __debug__ or not os.getuid() or {n for _, n in socket.if_nameindex()} != {"lo"}:
        raise SystemExit("run unprivileged with assertions and only loopback")
    if any(
        k.startswith(("GOOGLE_", "CLOUD_", "DB_", "REGISTRY_", "PGHOST", "PGSERVICE")) for k in os.environ
    ):
        raise SystemExit("empty environment required")
    pg = Path(os.environ["PG15_BIN"]).resolve()
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="ac_lab_") as run:
        home = Path(run)
        data = home / "pg"

        def command(name, *args):
            subprocess.run([pg / name, "-D", data, *args], check=True, stdout=subprocess.DEVNULL)

        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        secret = secrets.token_urlsafe(32)
        password = home / "pw"
        password.write_text(secret + "\n")
        command(
            "initdb",
            "-U",
            "postgres",
            "--no-locale",
            "-E",
            "UTF8",
            "-A",
            "scram-sha-256",
            "--pwfile=" + str(password),
        )
        command(
            "pg_ctl",
            "-l",
            home / "server.log",
            "-o",
            f"-c unix_socket_directories='' -c listen_addresses=127.0.0.1 -p {port}",
            "-w",
            "start",
        )
        try:
            import psycopg

            with psycopg.connect(
                host="127.0.0.1",
                port=port,
                user="postgres",
                dbname="postgres",
                password=secret,
                sslmode="disable",
                autocommit=True,
            ) as c:
                assert c.execute("show data_directory").fetchone()[0] == str(data)
                assert c.execute("show listen_addresses").fetchone()[0] == "127.0.0.1"
                assert c.info.server_version // 10000 == 15
                c.execute("CREATE DATABASE ac_lab")
            env = dict(
                HOME=run,
                PATH=os.environ["PATH"],
                PYTHONPATH=os.getenv("PYTHONPATH", ""),
                PYTHONDONTWRITEBYTECODE="1",
                AC_LAB_DIRECTORY=str(data),
                AC_ISOLATED="1",
                AC_WORKER="1",
                REGISTRY_DB_URL=f"postgresql+psycopg://postgres:{secret}@127.0.0.1:{port}/ac_lab",
            )
            if os.getenv("AC_WIRE_DIR"):
                output = Path(os.environ["AC_WIRE_DIR"]).resolve()
                output.mkdir(mode=0o700, exist_ok=False)
                env["AC_WIRE_DIR"] = str(output)
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "-p",
                    "no:cacheprovider",
                    "-qs",
                    "tests/ac_pg15_cases.py",
                    *sys.argv[1:],
                ],
                env=env,
                cwd=root,
            )
            return result.returncode
        finally:
            command("pg_ctl", "-m", "fast", "-w", "stop")


if __name__ == "__main__":
    raise SystemExit(main())
