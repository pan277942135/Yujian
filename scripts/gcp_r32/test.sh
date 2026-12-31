set -euo pipefail
name=r32-test-$$
export PYTHONDONTWRITEBYTECODE=1
docker32(){ sudo -n docker "$@"; }
docker32 run --rm --network none -v "$PWD/scripts/gcp_r32:/checks:ro" yujian-r32-admin:local python /checks/auth_probe.py
docker32 run --rm -d --name "$name" --network none -e POSTGRES_DB=yujian_r3 -e POSTGRES_HOST_AUTH_METHOD=trust postgres:15-bookworm
trap 'docker32 stop "$name-web" "$name" >/dev/null 2>/dev/null || true' EXIT
until docker32 exec "$name" pg_isready -h 127.0.0.1 -U postgres; do sleep 1; done
docker32 run --name "$name-web" --rm --network container:"$name" -v "$PWD/scripts/gcp_r32:/checks:ro" yujian-r32-admin:local python /checks/fixture.py &
pid=$!
sleep 4
docker32 run --rm --network container:"$name" -v "$PWD/scripts/gcp_r32:/checks:ro" yujian-r32-admin:local python /checks/probe.py
docker32 exec "$name" createdb -U postgres r32_rehearsal
docker32 run --rm --network container:"$name" -v "$PWD/scripts/gcp_r32:/checks:ro" -v "$PWD/app/admin_r32:/lab:ro" yujian-r32-admin:local python /checks/rehearse.py
