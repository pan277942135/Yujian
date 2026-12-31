#!/usr/bin/env bash
set -euo pipefail
docker_cmd=(docker)
if ! docker info >/dev/null 2>&1; then docker_cmd=(sudo -n docker); fi
id=$("${docker_cmd[@]}" run -d --rm -e POSTGRES_HOST_AUTH_METHOD=trust -p 127.0.0.1::5432 postgres:15-bookworm)
trap '"${docker_cmd[@]}" stop -t 2 "$id" >/dev/null' EXIT
port=$("${docker_cmd[@]}" port "$id" 5432/tcp | cut -d: -f2)
for i in {1..30}; do
  if "${docker_cmd[@]}" exec "$id" pg_isready -h 127.0.0.1 -U postgres >/dev/null; then break; fi
  sleep 1
done
export R3_ISOLATED_TEST=1 REGISTRY_DB_URL="postgresql+psycopg://postgres@127.0.0.1:$port/postgres"
"${PYTHON:-python3}" -m pytest -q --tb=short scripts/gcp_r31/test_gateway.py
