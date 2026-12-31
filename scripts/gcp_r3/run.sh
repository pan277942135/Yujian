#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
mode=${1:-plan}
case "$mode" in plan|prepare|apply|verify|resume|rollback) ;; *) exit 2;; esac
base="$HOME/yujian-backend/evidence/gcp-r3"
mkdir -p "$base"
chmod 700 "$base"
exec 9>"$base/run.lock"
flock -n 9 || { echo 'R3 已在运行'; exit 4; }
export R3_EVIDENCE="$base" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
export REGISTRY_DB_URL=sqlite:///:memory:
unset CLOUD_SQL_CONNECTION_NAME DB_PASSWORD USER_JWT_SECRET FEEDBACK_INGEST_KEY
if ! command -v gcloud >/dev/null; then
  echo 'BLOCKED 缺少 gcloud，未访问云端'
  exit 3
fi
if [[ -z "${R3_PROJECT:-}" && "$mode" == resume && -t 0 ]]; then
  if ! gcloud auth list --format='value(account)' | grep -Fxq 'pan277942135@gmail.com'; then
    gcloud auth login pan277942135@gmail.com --no-launch-browser --no-activate
  fi
  gcloud --account=pan277942135@gmail.com projects list --filter='lifecycleState=ACTIVE AND projectId!=gemini-api-project-503706' --format='table(projectId,projectNumber)'
  read -rp '输入新项目 ID（不会自动开通结算） ' R3_PROJECT
  export R3_PROJECT
fi
python_bin=python3
if [[ "$mode" != plan ]]; then
  lock=scripts/gcp_r3/tools.lock
  env="$base/venv-$(sha256sum "$lock" | cut -c1-12)"
  if [[ ! -f "$env/installed" ]]; then
    if command -v python3.12 >/dev/null && python3.12 -m venv "$env"; then
      :
    else
      # Install an isolated interpreter when the VM runs older Debian.
      python3 -m pip install --quiet --target "$base/bootstrap" uv==0.9.26
      "$base/bootstrap/bin/uv" venv --python 3.12 --seed --allow-existing "$env"
    fi
    "$env/bin/python" -m pip install --quiet --retries 3 --timeout 60 -r "$lock"
    touch "$env/installed"
  fi
  python_bin="$env/bin/python"
fi
exec timeout --foreground 6h "$python_bin" -c 'import sys; from scripts.gcp_r3.run import start; start(sys.argv[1])' "$mode"
