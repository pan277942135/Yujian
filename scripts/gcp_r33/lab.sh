set -euo pipefail
umask 077
name=r33-lab-$$
d(){ sudo -n docker "$@"; }
d run --rm -d --name "$name" --network none -e POSTGRES_DB=r33_lab -e POSTGRES_HOST_AUTH_METHOD=trust postgres:15-bookworm
trap 'd stop "$name" >/dev/null' EXIT
for i in {1..30}; do if d exec "$name" pg_isready -h 127.0.0.1 -U postgres >/dev/null; then break; fi; sleep 1; done
d run --rm --network container:"$name" -v "$PWD/scripts/gcp_r33:/checks:ro" -v "$PWD/app/admin_r33:/lab:ro" yujian-r32-admin:local python /checks/rehearse.py
