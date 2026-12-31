#!/bin/bash
set -euo pipefail
unset PYTHONOPTIMIZE
umask 077
cd "$(dirname "$0")/../.."
base="$HOME/yujian-backend/evidence/gcp-r33"
mkdir -p "$base"
exec 9>"$base/run.lock"
flock -n 9 || exit 75
case "${1:-}" in
plan|resume) ;;
rollback|verify) exec python3 scripts/gcp_r33/release.py "$1";;
deploy) bash scripts/gcp_r33/build.sh; exec python3 scripts/gcp_r33/release.py deploy;;
*) exit 64;;
esac
out=$(mktemp -d "$base/$(date -u +%Y%m%dT%H%M%SZ)-XXXX")
echo "$out"
trap 'echo $? > "$out/exit"' EXIT
sha256sum scripts/gcp_r33/*.{py,sh} > "$out/steps"
p=project-9ed80efd-dc7c-4960-b6b
g(){ gcloud --project="$p" "$@"; }
test "$(g config get project)" = "$p"
test "$(g projects describe "$p" --format='value(projectNumber)')" = 675975160410
g auth list --filter=status:ACTIVE --format='value(account)' | grep -q .
g run services list --region asia-east1 --format='json(metadata.name,status.traffic,spec.template.spec.serviceAccountName,spec.template.spec.containers.image,spec.template.metadata.annotations)' > "$out/services"
g sql instances describe yujian-r3 --format='json(databaseVersion,settings.tier,state)' > "$out/sql"
g storage buckets describe "gs://$p-r3-media" --format=json > "$out/bucket"
g storage buckets get-iam-policy "gs://$p-r3-media" > "$out/policy"
python3 - "$p" <<'PY' | sudo -n docker run --rm -i --network=host --name "r33-read-$$" -v "$PWD/scripts/gcp_r33:/probe:ro" sha256:4d683f9f14364592d950173af813bd06b32e92839c0f152693dbbfa5e873ed7a python /probe/probe.py > "$out/report.tmp"
import subprocess,json,sys
def g(*args):
    return subprocess.check_output(['gcloud','--project='+sys.argv[1],*args],text=True).strip()
print(json.dumps(dict(access=g('auth','print-access-token'),identity=g('auth','print-identity-token'),pw=g('secrets','versions','access','1','--secret=yujian-r32-admin-reader'))))
PY
mv "$out/report.tmp" "$out/report.json"
if [[ ! -e "$base/first" ]]; then ln "$out/report.json" "$base/first"; fi
sha256sum "$base/first" "$out/report.json" > "$out/digests"
python3 -B scripts/gcp_r33/reconcile.py "$base/first" "$out/report.json" | tee "$out/delta.json"
[[ $1 == plan ]] || { echo '写入关闭，未通过发布验收'; exit 2; }
