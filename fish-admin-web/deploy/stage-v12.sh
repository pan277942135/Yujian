#!/usr/bin/env bash
# Stage an audited bundle only. Never changes current or Nginx.
set -euo pipefail
root=${1:?absolute root}
package=${2:?absolute package directory}
version=${3:?expected full git sha}
[[ $root == /* && $root != / && $package == /* && $version =~ ^[0-9a-f]{40}$ ]]
dest="$root/releases/$version"
echo "preflight $dest"
test "$(cat "$package/site/version.txt")" = "$version"
test -s "$package/site/index.html"
if find "$package/site" -type l | grep -q .;then exit 1;fi
manifest(){
 (cd "$1" && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum)
}
cmp "$package/SHA256SUMS" <(manifest "$package/site")
[[ ${4:-} == --apply ]] || exit 0
test "$(cat "$package/mode")" = java-verified || { echo 'Unverified contract or login: refusing stage'; exit 2; }
if [[ -e $dest ]]; then
 cmp "$package/SHA256SUMS" <(manifest "$dest/fish-admin")
 exit 0
fi
mkdir -p "$root/releases"
tmp=$(mktemp -d "$root/releases/.staging.XXXXXXXX")
mkdir "$tmp/fish-admin"
cp -R "$package/site/." "$tmp/fish-admin/"
cmp "$package/SHA256SUMS" <(manifest "$tmp/fish-admin")
install -m 644 "$package/SHA256SUMS" "$tmp/SHA256SUMS"
chmod 755 "$tmp"
mv -T "$tmp" "$dest"
