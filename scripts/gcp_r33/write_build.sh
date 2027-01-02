set -euo pipefail
d(){ sudo -n docker "$@"; }
test "$(d image inspect yujian-r33-read:local --format '{{.Id}}')" = sha256:daaf062d8113ce32a9e27cb5d4b4efe6b2767f3c4d7ab2bf18c2dac0bc2b6bb7
tar cf - -C scripts/gcp_r33 Writer.Dockerfile -C ../../app/admin_r33 core.py writer.py | d build -f Writer.Dockerfile -t yujian-r33-writer:local -
tar cf - -C scripts/gcp_r33 Web.Dockerfile -C ../../app/admin_r32 index.html ui.js style.css reader.py web/main.py web/bridge.py | d build -f Web.Dockerfile -t yujian-r33-owner:local -
