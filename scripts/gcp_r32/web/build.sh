set -euo pipefail
cd "$(dirname "$0")/../../.."
tar -cf - -C scripts/gcp_r32/web Dockerfile extra.lock -C .. requirements.lock -C ../../app/admin_r32 reader.py index.html ui.js style.css web/main.py web/login.html web/login.js web/login.css web/session.js | sudo -n docker build -t yujian-r32-web:local -
