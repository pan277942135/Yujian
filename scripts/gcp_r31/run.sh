#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
mode=${1:-status}
case "$mode" in plan|prepare|resume|verify|rollback|status|private) ;; *) exit 2;; esac
root="$HOME/yujian-backend/evidence/gcp-r31"
mkdir -p "$root"
chmod 700 "$root"
exec 9>"$root/run.lock"
flock -n 9 || { echo 'R31_BUSY'; exit 4; }
if [[ -z "${YJ_R31_RUN:-}" ]]; then
  if [[ -s "$root/current" ]]; then YJ_R31_RUN=$(cat "$root/current"); else YJ_R31_RUN=$(date -u +%Y%m%dT%H%M%SZ); fi
fi
[[ "$YJ_R31_RUN" =~ ^[0-9]{8}T[0-9]{6}Z$ ]]
out="$root/$YJ_R31_RUN"
mkdir -p "$out"
chmod 700 "$out"
echo "$YJ_R31_RUN" >"$root/current"
export YJ_R31_OUT="$out" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
export ANDROID_ROOT="${ANDROID_ROOT:-$HOME/yujian/src}"
export PATH="$HOME/Android/Sdk/platform-tools:$PATH"
export REGISTRY_DB_URL=sqlite:///:memory:
unset CLOUD_SQL_CONNECTION_NAME DB_PASSWORD USER_JWT_SECRET FEEDBACK_INGEST_KEY
if ! test -x "$out/venv/bin/python"; then
  python3 -m venv "$out/venv"
  timeout 600 "$out/venv/bin/pip" install --disable-pip-version-check -r scripts/gcp_r3/tools.lock pytest httpx==0.28.1 >"$out/pip.log" 2>&1
fi
exec "$out/venv/bin/python" -m scripts.gcp_r31.ops "$mode"
