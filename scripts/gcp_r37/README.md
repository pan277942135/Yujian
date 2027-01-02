#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
umask 077
export E="$HOME/yujian-backend/evidence/gcp-r37" ANDROID_ROOT="$(realpath ../android)"
export YJ_R31_OUT="$E"
exec 9>"$E/task.lock"
flock -n 9 || exit 75
export PATH="$HOME/yujian/tools/r161-browser/bin:$PATH"
export PYTHON="$E/../gcp-r31/20261231T085800Z/venv/bin/python"
case "${1:-status}" in
  account|slots|negative) "$PYTHON" -m scripts.gcp_r37.joint "$1" ;;
  enable-entry|verify-entry|undo-entry) "$PYTHON" scripts/gcp_r37/entry.py "$1" ;;
  public) "$PYTHON" -m scripts.gcp_r37.public ;;
  delivery|private-test|web-qa) bash scripts/gcp_r37/android.sh "$1" ;;
  recovery) "$PYTHON" -m scripts.gcp_r37.recovery ;;
  device) bash scripts/gcp_r37/device.sh ;;
  review) python3 scripts/gcp_r37/review.py ;;
  report) python3 scripts/gcp_r37/results.py; python3 docs/backend/gcp-r37/kit.py report "$E" ;;
  pg) bash scripts/gcp_r31/local.sh ;;
  web) python3 scripts/gcp_r33/unified_ui_test.py && bash scripts/gcp_r33/owner_test.sh ;;
  resume) python3 scripts/gcp_r37/checks.py; python3 scripts/gcp_r37/release.py resume ;;
  status|verify|rollback) python3 scripts/gcp_r37/release.py "$@" ;;
  *) exit 64 ;;
esac

## 原 HTTPS 入口

仅在明确批准 Web 服务账号对私有网关的单项调用授权后运行 `enable-entry`。先确保本轮隔离检查通过。该命令只为原域名接入原网关，不开放匿名管理接口。验证匿名健康、物种、用户拒读、文档和管理拒读。失败恢复本次修订和新增的调用授权。用 `verify-entry` 复验，用 `undo-entry` 撤回。已启用时需先撤回此入口再回退更早的 Web 修订。

`web-qa` 只接受带受验 Web 及网关修订的回执。测试账号固定到安装环境，密码由系统密钥加密，仅保存在不参与备份的应用私有目录。退出后可使用登录页的一键入口。用 `recovery` 在 R37_A 的第二个 Android 用户验证私有账号恢复，要求安装本轮内测 APK 和测试包，并先执行 `account`。该测试不授予公网验收。
