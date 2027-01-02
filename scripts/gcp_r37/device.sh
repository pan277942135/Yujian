#!/usr/bin/env bash
set -euo pipefail
serial=emulator-5636
device(){ timeout 300 adb -s "$serial" "$@"; }
[[ $(device emu avd name | tr -d '\r' | head -1) == R37_A ]]
[[ $(device shell getprop sys.boot_completed) == 1 ]]
[[ $(device shell getprop ro.build.version.sdk) == 36 ]]
bundle="$E/private-test-$(git -C "$ANDROID_ROOT" rev-parse HEAD)"
(cd "$bundle"; sha256sum -c hashes)
device install -r "$bundle/app.apk"
device install -r "$bundle/test.apk"
device shell am instrument -w -e class com.yujian.ai.FishKnowledgeContractTest com.yujian.ai.uiv2.test/androidx.test.runner.AndroidJUnitRunner >"$E/fish-contract.log"
cat "$E/fish-contract.log"
"$PYTHON" - <<'PY'
import json
from scripts.gcp_r31 import ops,private_probe
prior=ops.OUT.parent/'gcp-r31/20261231T085800Z/checkpoint.json'
ops.s.update(json.loads(prior.read_text()))
private_probe.probe('emulator-5636','com.yujian.ai.uiv2','first')
PY
grep -Eq 'OK \([1-9][0-9]* tests\)' "$E/fish-contract.log"
