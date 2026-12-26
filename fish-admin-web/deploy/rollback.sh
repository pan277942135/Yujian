#!/usr/bin/env bash
set -euo pipefail
root=${1:?absolute release root}; version=${2:?target release}
[[ $root == /* && $root != / && $version =~ ^[a-zA-Z0-9_-]+$ ]]
echo "switch current -> releases/$version"
[[ ${3:-} == --apply ]] || exit 0
target="releases/$version"
test -s "$root/$target/fish-admin/index.html"
test "$(cat "$root/$target/fish-admin/version.txt")" = "$version"
ln -s "$target" "$root/.next-$$"
mv -Tf "$root/.next-$$" "$root/current"
