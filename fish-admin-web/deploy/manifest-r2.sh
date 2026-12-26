#!/usr/bin/env bash
# Run from a bundle root, use both manifest forms to keep V1.2 compatibility.
set -euo pipefail
test -s site/index.html
test -s site/version.txt
test -s mode
if [[ -n $(find site -type l -print -quit) ]];then exit 1;fi
(cd site;find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum) >SHA256SUMS
(cd site;sha256sum --strict -c ../SHA256SUMS)
{ printf 'mode\0SHA256SUMS\0'; find site -type f -print0; } | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS.root
awk 'length($1)!=64 || $1!~/^[0-9a-f]+$/ || substr($0,65,2)!="  " {exit 1}' SHA256SUMS.root
sha256sum --strict -c SHA256SUMS.root
