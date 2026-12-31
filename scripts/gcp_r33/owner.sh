set -euo pipefail
umask 077
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")/../.."
exec 9>"$HOME/yujian-backend/evidence/gcp-r33/run.lock"
flock -n 9 || exit 75
case "$1" in
deploy) bash scripts/gcp_r33/write_build.sh;;
rollback|verify) ;;
*) exit 64;;
esac
exec python3 scripts/gcp_r33/write_release.py "$1"
