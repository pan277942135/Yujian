#!/usr/bin/env bash
set -euo pipefail
umask 077
mode=${1:?private-test or delivery}
cfg="$E/mobile.json"
if [[ $mode == web-qa ]]; then
  "$PYTHON" scripts/gcp_r37/entry.py verify-entry
  sha=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["backend_sha"])' "$cfg")
  args=(-Pyujian.r37Qa=true -Pyujian.mobileConfig="$cfg" -Pyujian.backendSha="$sha")
elif [[ $mode == delivery ]]; then
  python3 docs/backend/gcp-r37/kit.py config "$cfg"
  sha=$("$PYTHON" - "$cfg" <<'PY'
import sys,json
from pathlib import Path
sys.path.insert(0,'docs/backend/gcp-r31')
from mobile_probe import Client,check
from scripts.gcp_r31.ops import verify_service, s, build_tag, public, policy, SERVICE
cfg=json.loads(Path(sys.argv[1]).read_text())
s.update(json.loads((Path(sys.argv[1]).parent.parent/'gcp-r31/20261231T085800Z/checkpoint.json').read_text()))
rev,url=verify_service()
assert public(policy(SERVICE)) and cfg['revision']==rev and cfg['url']==url
assert s['image'].endswith('@'+cfg['image_digest']) and cfg['backend_sha']==s['backend_sha'] and build_tag()[1]==s['source']
with Client(url) as c:
    from contextlib import redirect_stdout
    with redirect_stdout(sys.stderr):
        check(c)
print(cfg['backend_sha'])
PY
)
  args=(-Pyujian.mobileConfig="$cfg" -Pyujian.backendSha="$sha")
elif [[ $mode == private-test ]]; then
  url=https://yujian-r31-mobile-g5jwioga4q-de.a.run.app
  args=(-Pyujian.r37Qa=true -PYUJIAN_API_BASE_URL="$url" -PYUJIAN_FISH_KNOWLEDGE_BASE_URL="$url" -PYUJIAN_FEEDBACK_BASE_URL="$url")
else exit 64; fi
repo=$PWD
export ANDROID_HOME=${ANDROID_HOME:-$HOME/Android/Sdk}
cd "$ANDROID_ROOT"
test "$(git branch --show-current)" = codex/r37-mobile
test -z "$(git status --porcelain)"
export SOURCE_SHA=$(git rev-parse HEAD)
exec 8>"$E/android-build.lock"
flock -w 600 8
if [[ -f $HOME/location31/sdk/local.gradle ]]; then export L="$HOME/location31"; args+=(-I "$HOME/location31/sdk/local.gradle"); fi
./gradlew --max-workers=1 --build-cache "${args[@]}" -Pyujian.amap=enabled -PyujianAcceptanceAbi=x86_64,arm64-v8a :app:assembleDebug :app:assembleDebugAndroidTest
dest="$E/$mode-$SOURCE_SHA"
mkdir -p "$dest"
cp app/build/outputs/apk/debug/app-debug.apk "$dest/app.apk"
cp app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk "$dest/test.apk"
signer=$(find "$ANDROID_HOME/build-tools" -name apksigner | sort -V | tail -1)
python3 "$repo/scripts/gcp_r37/inspect_apk.py" "$mode" "$dest" | tee "$dest/inspection.log"
cd "$dest"
for apk in app.apk test.apk; do "$signer" verify --print-certs "$apk" | grep 'certificate SHA-256'; done
sha256sum *.apk | tee hashes
