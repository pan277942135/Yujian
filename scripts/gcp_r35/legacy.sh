#!/bin/bash
# Local UI rollback rehearsal. No cloud calls, no revision traffic changes.
set -euo pipefail
umask 077
base=b91774fbf13e2f3671d26d01068fed9a66823ce7
old=$(mktemp -d)
echo "$old"
umask 022
git archive "$base" app/admin_r32 app/admin_r33 app/fish_knowledge scripts/gcp_r32 scripts/gcp_r33 | tar xf - -C "$old"
(
 cd "$old"
 tar cf - -C scripts/gcp_r33 Web.Dockerfile -C ../../app/admin_r32 ui.js style.css web/main.py web/bridge.py |
 docker build --network none -f Web.Dockerfile -t yujian-r35-original:lab -
 docker image inspect yujian-r35-original:lab --format '{{.Id}}'
 bash scripts/gcp_r33/owner_test.sh
)
