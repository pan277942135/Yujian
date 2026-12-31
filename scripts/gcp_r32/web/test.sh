set -eu
name=r323-browser-$$
sudo -n docker run -d --rm --name "$name" -p 127.0.0.1:8183:8183 -v "$PWD/scripts/gcp_r32/web/fixture.py:/fixture.py:ro" yujian-r32-web:local python /fixture.py
trap 'sudo -n docker logs "$name" 2>&1 | tail -22; sudo -n docker stop "$name" >/dev/null' EXIT
for i in {1..30}; do if curl -s -H 'Host: yujian-r32-web-675975160410.asia-east1.run.app' http://127.0.0.1:8183/ >/dev/null; then break; fi; sleep 1; done
python3 scripts/gcp_r32/web/browser_check.py
