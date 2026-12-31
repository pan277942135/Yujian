#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
python3 docs/backend/gcp-r32/guard.py
export R323="$HOME/yujian-backend/evidence/gcp-r32/browser-323"
mkdir -p "$R323"
exec 9>"$R323/lock"
flock -n 9 || exit 75
case "${1:-}" in
deploy|close) python3 scripts/gcp_r32/web/deploy.py "$1";;
*) exit 64;;
esac
