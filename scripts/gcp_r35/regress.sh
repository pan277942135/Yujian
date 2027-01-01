#!/bin/bash
# Only isolated local scripts. No owner, deploy or IAM operations.
set -euo pipefail
umask 077
out=$(mktemp -d)
echo "$out"
bash scripts/gcp_r35/build.sh >"$out/build" 2>&1
bash scripts/gcp_r33/write_test.sh >"$out/sql" 2>&1
bash scripts/gcp_r33/owner_test.sh >"$out/owner" 2>&1
bash scripts/gcp_r35/mobile.sh >"$out/mobile" 2>&1
sed '/web.reader.one =/a web.reader.query = lambda *args, **kwargs: []' scripts/gcp_r32/web/fixture.py > "$out/fixture.py"
chmod 644 "$out/fixture.py"
sed -e 's/yujian-r32-web:local/yujian-r35-web:lab/g' -e 's|$PWD/scripts/gcp_r32/web/fixture.py|'"$out"'/fixture.py|' scripts/gcp_r32/web/test.sh > "$out/auth.sh"
bash "$out/auth.sh" >"$out/auth" 2>&1
sed 's|yujian-r32-admin:local|-v "$PWD/app/admin_r32:/srv:ro" yujian-r32-admin:local|g' scripts/gcp_r32/test.sh > "$out/reader.sh"
bash "$out/reader.sh" >"$out/iam" 2>&1
echo "R35 regression passed"
