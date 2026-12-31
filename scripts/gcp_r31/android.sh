#!/usr/bin/env bash
# Only called after ops.verify has reread traffic, IAM, the digest, and real business receipts.
set -euo pipefail
umask 077
out=${YJ_R31_OUT:?}
export ANDROID_HOME=${ANDROID_HOME:-$HOME/Android/Sdk}
export PATH="$ANDROID_HOME/platform-tools:$PATH"
py="$out/venv/bin/python"
map="$out/mobile.json"
[[ "$(stat -c%a "$map")" == 600 ]]
sha=$("$py" -c 'import sys,json;print(json.load(open(sys.argv[1]))["backend_sha"])' "$map")
[[ "$sha" =~ ^[0-9a-f]{40}$ ]]
cd "${ANDROID_ROOT:?}"
git fetch origin main
export SOURCE_SHA=$(git rev-parse HEAD)
[[ "$SOURCE_SHA" == "$(git rev-parse origin/main)" && -z "$(git status --porcelain)" ]]
mkdir -p "$HOME/.local/state/yujian-qa"
exec 8>"$HOME/.local/state/yujian-qa/android-heavy.lock"
flock -w 120 8
python3 scripts/validate_control_plane_admission.py >"$out/admission"
pkg=com.yujian.ai.uiv2
mapfile -t avds < <(adb devices | awk '/^emulator-[0-9]+[[:space:]]+device$/{print $1}')
[[ ${#avds[@]} == 1 ]]
serial=${avds[0]}
device() { timeout 540 adb -s "$serial" "$@"; }
[[ $(device shell getprop ro.build.version.sdk) == 36 ]]
signer=$(find "$ANDROID_HOME/build-tools" -name apksigner | sort -V | tail -1)
cert() { "$signer" verify --print-certs "$1" | awk '/certificate SHA-256 digest:/{print $NF}'; }
bundle="$out/android-$SOURCE_SHA-$sha"
mkdir -p "$bundle"
if [[ ! -e "$bundle/hashes" ]]; then
  extra=()
  if [[ -f "$HOME/location31/sdk/local.gradle" ]]; then extra=(-I "$HOME/location31/sdk/local.gradle"); fi
  timeout 1400 ./gradlew --daemon --build-cache --max-workers=3 --console=plain "${extra[@]}" \
    -Pyujian.mobileConfig="$map" -Pyujian.backendSha="$sha" -Pyujian.amap=enabled \
    -PyujianAcceptanceAbi=x86_64,arm64-v8a :app:assembleDebug :app:assembleDebugAndroidTest \
    :application-core:testDebugUnitTest --tests '*MobileR31Test' >"$bundle/build.log" 2>&1
  cp app/build/outputs/apk/debug/app-debug.apk "$bundle/app.apk"
  cp app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk "$bundle/test.apk"
  "$py" - "$map" "$bundle/app.apk" <<'PY'
from pathlib import Path
import zipfile,json,sys
c = json.load(open(sys.argv[1]))
assert c['public_verified'] is True
for module in ('app', 'application-core'):
    config, = Path(module+'/build/generated/source/buildConfig/debug').rglob('BuildConfig.java')
    data = config.read_text()
    assert c['backend_sha'] in data and 'FEEDBACK_INGEST_KEY = "";' in data
    for key in ('USER_API','FISH_KNOWLEDGE','FEEDBACK'):
        assert key+'_BASE_URL = "'+c['url']+'";' in data
found=False
with zipfile.ZipFile(sys.argv[2]) as apk:
    for name in apk.namelist():
        if not name.endswith('.dex'): continue
        data=apk.read(name)
        found |= c['url'].encode() in data
        assert all(b not in data for b in [b'81.71.1.11',b'yujian-r3-test-',b'BEGIN PRIVATE KEY',b'X-Serverless-Authorization'])
assert found
PY
  (cd "$bundle" && sha256sum app.apk test.apk >hashes)
fi
(cd "$bundle" && sha256sum -c hashes)
for name in app test; do
  id=$pkg
  if [[ $name == test ]]; then id=$pkg.test; fi
  path=$(device shell pm path "$id" | sed -n '1s/^package://p')
  identity=$(cert "$bundle/$name.apk")
  [[ -n "$identity" ]]
  if [[ -n "$path" ]]; then
    device pull "$path" "$bundle/current.apk"
    [[ $(cert "$bundle/current.apk") == "$identity" ]]
    if cmp -s "$bundle/current.apk" "$bundle/$name.apk"; then continue; fi
  fi
  device install -r -t "$bundle/$name.apk" | grep -q Success
  path=$(device shell pm path "$id" | sed -n '1s/^package://p')
  [[ $(device shell sha256sum "$path" | cut -d' ' -f1) == $(sha256sum "$bundle/$name.apk" | cut -d' ' -f1) ]]
done
for round in first regression; do
  [[ ! -e "$bundle/$round.ok" ]] || continue
  [[ ! -e "$bundle/$round.pending" ]] || exit 9
  touch "$bundle/$round.pending"
  key=r31_$(openssl rand -hex 8)
  for phase in live cold; do
    device shell am force-stop "$pkg"
    log="$bundle/$round-$phase"
    device shell am instrument -w -e class com.yujian.ai.MobileR31RuntimeTest -e synthetic "$key" \
      -e phase "$phase" "$pkg.test/androidx.test.runner.AndroidJUnitRunner" >"$log"
    grep -Fq 'OK (1 test)' "$log"
  done
  mv "$bundle/$round.pending" "$bundle/$round.ok"
done
