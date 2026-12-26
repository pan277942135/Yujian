#!/usr/bin/env bash
# Verify both releases before touching current. Existing static site only.
set -euo pipefail
root=${1:?absolute deployment root}
version=${2:?release SHA}
[[ $root == /* && $root != / && $version =~ ^[0-9a-f]{40}$ ]]
cd "$(dirname "$0")"
prior=$(readlink "$root/current")
[[ $prior =~ ^releases/[0-9a-f]{40}$ ]]
old=${prior#releases/}
function verify_release(){
 local release="$root/releases/$1"
 test -s "$release/fish-admin/index.html"
 test "$(cat "$release/fish-admin/version.txt")" = "$1"
 test ! -L "$release" && test ! -L "$release/fish-admin"
 (cd "$release/fish-admin"; find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum) | cmp - "$release/SHA256SUMS"
}
verify_release "$old"
verify_release "$version"
echo "verified $old -> $version"
[[ ${3:-} == --apply ]] || exit 0
exec 9>"$root/.switch.lock"
flock -n 9
test "$(readlink "$root/current")" = "$prior"
function probe(){
 local url=https://81.71.1.11
 local args=(--max-time 10 --fail --silent --show-error --proto =https)
 local served
 served=$(curl "${args[@]}" "$url/fish-admin/version.txt") &&
 test "$served" = "$1" &&
 curl "${args[@]}" -o /dev/null "$url/health" &&
 curl "${args[@]}" -o /dev/null "$url/api/v1/fish/species"
}
probe "$old"
function recover(){
 local code=$?
 trap - EXIT
 if [[ $(readlink "$root/current") == "releases/$version" && $version != "$old" ]];then
    echo 'New release failed, reverting this switch only' >&2
    bash rollback.sh "$root" "$old" --apply
    probe "$old" || echo "CRITICAL: recheck previous version" >&2
 fi
 exit "$code"
}
trap recover EXIT
bash rollback.sh "$root" "$version" --apply
probe "$version"
trap - EXIT
