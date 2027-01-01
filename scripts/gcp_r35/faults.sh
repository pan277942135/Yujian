#!/bin/bash
set -euo pipefail
umask 077
name=r35-fault-$$
docker run --rm -d --name "$name" --network none -e POSTGRES_DB=yujian_r3 -e POSTGRES_HOST_AUTH_METHOD=trust postgres:15-bookworm
trap 'docker stop "$name" >/dev/null' EXIT
for i in {1..30}; do if docker exec "$name" pg_isready -h 127.0.0.1 -U postgres >/dev/null; then break; fi; sleep 1; done
docker run --rm --network container:"$name" -v "$PWD/app/admin_r33:/writer:ro" \
 -v "$PWD/app/fish_knowledge:/models:ro" -v "$PWD/scripts/gcp_r33:/tools:ro" \
 -v "$PWD/scripts/gcp_r35:/lab:ro" yujian-r33-read:local python /lab/faults.py
