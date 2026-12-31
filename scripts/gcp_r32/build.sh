set -euo pipefail
tar -C scripts/gcp_r32 -cf - Dockerfile requirements.lock -C ../../app/admin_r32 reader.py index.html ui.js style.css | sudo -n docker build -t yujian-r32-admin:local -
