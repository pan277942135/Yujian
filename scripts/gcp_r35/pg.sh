#!/bin/bash
# Exercise the two tests that the SQLite CI job skips.
set -euo pipefail
umask 077
out=$(mktemp -d)
name=r35-pg-$$
echo "$out"
mkdir "$out/socket"
docker run --rm --network none --name "$name" -d -v "$out/socket:/var/run/postgresql" -e POSTGRES_HOST_AUTH_METHOD=trust postgres:15-bookworm -c listen_addresses=
trap 'docker stop "$name" >/dev/null' EXIT
for i in {1..30}; do if docker exec "$name" pg_isready -U postgres >/dev/null; then break; fi; sleep 1; done
export CLOUD_SQL_CONNECTION_NAME='' R3_ISOLATED_TEST=1 R3_TEST_IMAGE=yujian-r3:1fcd2930c14a263911d3e08d9a7e7713a3220d43
export REGISTRY_DB_URL="postgresql+psycopg://postgres@/postgres?host=$out/socket"
python3 -m pytest -q tests/test_r3.py::test_business tests/test_r3_restore.py::test_historical_restore_and_atomic_import
