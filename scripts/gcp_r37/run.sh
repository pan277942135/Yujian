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
  conflicts) "$PYTHON" -m scripts.gcp_r37.conflicts ;;
  sources) "$PYTHON" -m scripts.gcp_r37.sources ;;
  account|slots|negative) "$PYTHON" -m scripts.gcp_r37.joint "$1" ;;
  enable-entry) python3 scripts/gcp_r37/checks.py; "$PYTHON" -m pytest -q scripts/gcp_r37/test_relay.py; "$PYTHON" scripts/gcp_r37/entry.py "$1" ;;
  verify-entry|undo-entry) "$PYTHON" scripts/gcp_r37/entry.py "$1" ;;
  public) "$PYTHON" -m scripts.gcp_r37.public ;;
  delivery|private-test|web-qa) bash scripts/gcp_r37/android.sh "$1" ;;
  qa-session) "$PYTHON" -m scripts.gcp_r37.recovery provision ;;
  recovery) "$PYTHON" -m scripts.gcp_r37.recovery ;;
  ui) bash scripts/gcp_r37/ui.sh ;;
  device) bash scripts/gcp_r37/device.sh ;;
  review) python3 scripts/gcp_r37/review.py ;;
  report) python3 scripts/gcp_r37/results.py; python3 docs/backend/gcp-r37/kit.py report "$E" ;;
  pg) bash scripts/gcp_r31/local.sh ;;
  web) python3 scripts/gcp_r33/unified_ui_test.py && bash scripts/gcp_r33/owner_test.sh ;;
  resume) python3 scripts/gcp_r37/checks.py; python3 scripts/gcp_r37/release.py resume ;;
  status|verify|rollback) python3 scripts/gcp_r37/release.py "$@" ;;
  *) exit 64 ;;
esac
