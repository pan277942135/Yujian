set -euo pipefail
umask 077
python3 - "$@" <<'PY' | sudo -n docker run --rm -i --network=host -v "$PWD/scripts/gcp_r33:/tools:ro" yujian-r33-read:local python /tools/dbtool.py
import subprocess,json,sys
def g(*args):
    return subprocess.check_output(['gcloud','--project=project-9ed80efd-dc7c-4960-b6b',*args],text=True).strip()
def get(name):
    return g('secrets','versions','access','1','--secret='+name)
print(json.dumps(dict(access=g('auth','print-access-token'),migration=get('yujian-r3-migration'),password=get("yujian-r33-db") if sys.argv[1:]==["grant"] else None)))
PY
