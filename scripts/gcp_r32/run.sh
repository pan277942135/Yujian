#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
python3 docs/backend/gcp-r32/guard.py
export P=project-9ed80efd-dc7c-4960-b6b R=asia-east1 S=yujian-r32-admin
export D="$HOME/yujian-backend/evidence/gcp-r32/$P"
mkdir -p "$D"
exec 9>"$D/lock"
flock -n 9 || exit 75
export OUT=$(mktemp -d "$D/$(date -u +%Y%m%dT%H%M%SZ)-XXXX")
echo "$OUT"
trap 'echo $? > "$OUT/exit"' EXIT
git rev-parse HEAD origin/main > "$OUT/refs"
git status --short > "$OUT/status"
case ${1:-} in
plan|resume|verify|rollback) echo "$1" > "$OUT/phase"; python3 scripts/gcp_r32/ops.py "$1";;
*) exit 64;;
esac
