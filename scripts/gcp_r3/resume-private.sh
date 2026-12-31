#!/usr/bin/env bash
# Explicit opt-in via the operator's one-line command. Never run with sudo.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
test "${1:-}" = "--private-vpc" || { echo '需明确指定 --private-vpc'; exit 2; }
export R3_PROJECT="project-9ed80efd-dc7c-4960-b6b"
export R3_PRIVATE_VPC=1
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)"
test -z "$(git status --porcelain --untracked-files=no)"
base="$HOME/yujian-backend/evidence/gcp-r3"
test -s "$base/$R3_PROJECT/state.json" || { echo '当前用户没有授权断点，停止'; exit 3; }
if command -v yj-power >/dev/null; then yj-power hold 8h; fi
docker info >/dev/null
if ! gcloud auth print-access-token --account=pan277942135@gmail.com >/dev/null 2>&1; then
  gcloud auth login pan277942135@gmail.com --no-launch-browser --no-activate
fi
echo 'R3.0.2 私网续跑，允许启用 Service Networking 并在缺失时创建 PSA 保留范围及连接。'
echo '不分配 SQL 公网 IP，不更改组织策略，不开放公网调用。'
bash scripts/gcp_r3/run.sh resume
echo 'R3.0.2 私有服务验证完成。当前未切换手机端。'
