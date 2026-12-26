#!/usr/bin/env bash
set -euo pipefail
[[ ${1:-} == --lab ]] || { echo 'dry-run: isolated loopback only'; exit 0; }
[[ $port =~ ^[0-9]+$ ]]
url=http://127.0.0.1:$port
function check_code(){
 local expected=$1 path=$2
 shift 2
 actual=$(curl --noproxy '*' --max-time 5 -sS -o /dev/null -w '%{http_code}' "$@" "$url$path")
 echo "$path $expected/$actual"
 test "$actual" = "$expected"
}
check_code 308 /fish-admin
check_code 401 /fish-admin/
check_code 401 /fish-admin/assets/none.js
auth=(-K "$root/curl.conf")
check_code 200 /fish-admin/ "${auth[@]}"
check_code 200 /fish-admin/grass/3 "${auth[@]}"
check_code 404 /fish-admin/missing.png "${auth[@]}"
check_code 404 /fish-admin/assets/none.js "${auth[@]}"
check_code 403 /fish-admin/index.html "${auth[@]}" -X POST
check_code 413 /fish-admin/index.html "${auth[@]}" -X POST -H 'Content-Length: 12582913' -H 'Expect: 100-continue'
function read_lab(){
 curl -fsS --max-time 5 --noproxy '*' "${auth[@]}" "$url$1"
}
cmp dist/index.html <(read_lab /fish-admin/grass/3)
for f in dist/assets/*; do
 path=/fish-admin/assets/${f##*/}
 cmp "$f" <(read_lab "$path")
 curl -fsSI --noproxy '*' "${auth[@]}" "$url$path" | grep -i immutable
done
curl -fsSI --noproxy '*' "${auth[@]}" "$url/fish-admin/" | grep -i no-store
echo T34 PASS
check_code 403 /api/v1/fish/admin/species
check_code 403 /api/v1/fish/admin/species "${auth[@]}" -X POST
test "$(read_lab /api/v1/fish/species)" = old-api
test "$(read_lab /)" = welcome
echo T35 PASS
for v in A B A; do
 bash deploy/rollback.sh "$root" "$v" --apply
 actual=$(read_lab /fish-admin/version.txt)
 echo "expected $v actual $actual"
 test "$actual" = "$v"
done
echo T36 PASS
