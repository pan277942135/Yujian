#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
python3 -B test_offline.py
case "${1:-offline}" in
 offline) args=() ;;
 observe) args=(--cloud --db) ;;
 *) echo "usage: bash start.sh [offline|observe]"; exit 2;;
esac
rc=0
log=$(python3 -B audit.py "${args[@]}") || rc=$?
printf '%s\n' "$log"
if [[ "$rc" != 0 && "$rc" != 3 ]];then exit "$rc";fi
p=$(printf '%s\n' "$log"|sed -n 's/^PRIVATE //p')
test -n "$p" && test -f "$p/inventory.json" || exit 1
python3 -B join.py "$p/inventory.json"
if [[ "${1:-offline}" == observe ]];then
  python3 -B prior.py > "$p/r3-historical.json" || rc=3
fi
echo "LOCAL_OUTPUT=$p · review coverage before using · rc=$rc"
exit "$rc"
