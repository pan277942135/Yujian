#!/usr/bin/env bash
set -euo pipefail
root=${1:?absolute release root}; version=${2:?version}
[[ $root == /* && $root != / && $version =~ ^[a-zA-Z0-9_-]+$ ]]
dest="$root/releases/$version"
echo "prepare dist -> $dest/fish-admin"
[[ ${3:-} == --apply ]] || exit 0
test -s dist/index.html
mkdir -p "$root/releases"
mkdir "$dest"
cp -R dist "$dest/fish-admin"
printf '%s\n' "$version" > "$dest/fish-admin/version.txt"
