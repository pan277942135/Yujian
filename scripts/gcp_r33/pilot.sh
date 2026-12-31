set -euo pipefail
umask 077
out="$HOME/yujian-backend/evidence/gcp-r33"
exec 9>"$out/run.lock"
flock -n 9 || exit 75
test -f "$out/owner.json"
test "$(cat "$out/owner.exit")" = 0
test -z "$(lslocks | grep gcp-r31 || true)"
test "$1" = check || test "$1" = pilot
python3 - "$1" <<'PY' | sudo -n docker run --rm -i --network=host --user "$(id -u):$(id -g)" -e PYTHONPATH=/writer -v "$PWD/scripts/gcp_r33/pilot.py:/pilot.py:ro" -v "$out:/out" yujian-r33-writer:local python /pilot.py
import json,subprocess,sys
def g(*args):
    return subprocess.check_output(['gcloud','--project=project-9ed80efd-dc7c-4960-b6b',*args],text=True).strip()
print(json.dumps(dict(mode=sys.argv[1],access=g('auth','print-access-token'),identity=g('auth','print-identity-token'),pw=g('secrets','versions','access','1','--secret=yujian-r33-db'))))
PY
