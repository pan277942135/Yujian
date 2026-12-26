#!/usr/bin/env bash
# Local fixtures, no network. Failure of a new version must restore previous.
set -euo pipefail
mkdir -p .lab
export ROOT=$(mktemp -d "$PWD/.lab/ops-r2-XXXXXX")
export OLD=$(printf '%040d' 1)
export NEW=$(printf '%040d' 2)
mkdir -p "$ROOT/bin"
cat > "$ROOT/bin/curl" <<'STUB'
#!/usr/bin/env bash
set -eu
if [[ ${!#} == */version.txt ]]; then
 actual=$(cat "$ROOT/current/fish-admin/version.txt")
 if [[ $actual == "$NEW" && ${FAIL:-} == yes ]];then exit 22;fi
 echo "$actual"
fi
STUB
chmod +x "$ROOT/bin/curl"
export PATH="$ROOT/bin:$PATH"
for v in "$OLD" "$NEW";do
 p=$ROOT/test-$v
 mkdir -p "$p/site"
 echo "$v" >"$p/site/version.txt"
 echo test >"$p/site/index.html"
 echo java-verified >"$p/mode"
 (cd "$p/site"; sha256sum ./index.html ./version.txt) >"$p/SHA256SUMS"
 bash deploy/stage-v12.sh "$ROOT" "$p" "$v" --apply
done
ln -s "releases/$OLD" "$ROOT/current"
if FAIL=yes bash deploy/switch-r2.sh "$ROOT" "$NEW" --apply;then exit 1;fi
test "$(readlink "$ROOT/current")" = "releases/$OLD"
bash deploy/switch-r2.sh "$ROOT" "$NEW" --apply
test "$(readlink "$ROOT/current")" = "releases/$NEW"
bash deploy/switch-r2.sh "$ROOT" "$OLD" --apply
test "$(readlink "$ROOT/current")" = "releases/$OLD"
echo "tampered" >"$ROOT/releases/$NEW/fish-admin/index.html"
if bash deploy/switch-r2.sh "$ROOT" "$NEW" --apply; then exit 1; fi
test "$(readlink "$ROOT/current")" = "releases/$OLD"
echo "PASS fixture rollback, switch, revert, tamper rejection"
