#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
umask 077
export E="$HOME/yujian-backend/evidence/gcp-r37" ANDROID_ROOT="$(realpath ../android)"
export YJ_R31_OUT="$E"
exec 9>"$E/task.lock"
flock -n 9 || exit 75
export PATH="$HOME/yujian/tools/r161-browser/bin:$PATH"
export PYTHON="$E/../gcp-r31/20261231T085800Z/venv/bin/python"
case "${1:-status}" in
  account|slots) "$PYTHON" -m scripts.gcp_r37.joint "$1" ;;
  pg) bash scripts/gcp_r31/local.sh ;;
  web) python3 scripts/gcp_r33/unified_ui_test.py && bash scripts/gcp_r33/owner_test.sh ;;
  status|resume|verify|rollback) python3 scripts/gcp_r37/release.py "$@" ;;
  *) exit 64 ;;
esac
