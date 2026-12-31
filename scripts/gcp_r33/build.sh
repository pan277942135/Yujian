set -euo pipefail
d(){ sudo -n docker "$@"; }
test "$(d inspect --type image yujian-r32-web:local --format '{{.Id}}')" = sha256:e046370c39fd20fe60963e60b53be79bffcc60c484517a74ffb0ee4d1cd319ad
tar cf - -C scripts/gcp_r33 Dockerfile -C ../../app/admin_r32 ui.js style.css web/main.py | d build --pull=false -t yujian-r33-read:local -
python3 - <<'PY' | d run --rm -i --network=host -v "$PWD/scripts/gcp_r33/check_slots.py:/check.py:ro" yujian-r33-read:local python /check.py
import subprocess,json
def g(*args):
    return subprocess.check_output(['gcloud','--project=project-9ed80efd-dc7c-4960-b6b',*args],text=True).strip()
print(json.dumps(dict(access=g('auth','print-access-token'),pw=g('secrets','versions','access','1','--secret=yujian-r32-admin-reader'))))
PY
