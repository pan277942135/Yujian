#!/usr/bin/env bash
set -euo pipefail
serial=emulator-5636
device(){ timeout 30 adb -s "$serial" "$@"; }
[[ $(device emu avd name | tr -d '\r' | head -1) == R37_A ]]
[[ $(device shell getprop ro.build.version.sdk) == 36 ]]
[[ $(device shell am get-current-user) == 0 ]]
classes=com.yujian.ai.LoginV2RuntimeTest,com.yujian.ai.AccountPrivacyRuntimeTest
log=$(mktemp "$E/ui-tests.XXXXXX")
timeout 600 adb -s "$serial" shell am instrument -w -e class "$classes" \
  com.yujian.ai.uiv2.test/androidx.test.runner.AndroidJUnitRunner >"$log" 2>&1
cp "$log" "$E/ui-tests.log"
grep -E '^(Error in |Tests run:|OK \()' "$log" || true
grep -Eq '^OK \(20 tests\)' "$log"
