#!/bin/bash
set -euo pipefail
umask 077
port=8395
if [[ ${1:-} == --navigation-only || ${1:-} == --media-only ]]; then port=8396; fi
kit=docs/backend/gcp-r35
out=$(mktemp -d)
echo "$out"
media=$(python3 -B "$kit/extract.py")
name=r35-lab-$$
docker run --rm -d --name "$name" -p 127.0.0.1:"$port":8393 -e POSTGRES_DB=yujian_r3 -e POSTGRES_HOST_AUTH_METHOD=trust postgres:15-bookworm -c listen_addresses=127.0.0.1
trap 'docker logs "$name-api" > "$out/api.log" 2>&1 || true; docker stop "$name-api" "$name" >/dev/null; docker container rm "$name-api" >/dev/null' EXIT
for i in {1..30}; do if docker exec "$name" pg_isready -h 127.0.0.1 -U postgres >/dev/null; then break; fi; sleep 1; done
sed -e '/web.reader.one = lambda/d' scripts/gcp_r32/web/fixture.py > "$out/fixture.py"
sed -e 's|/checks/web/fixture.py|/checks/fixture.py|' -e 's/^web.reader.query=.*/exec(open(\x27\/lab\/seed.py\x27).read())/' scripts/gcp_r33/fixture_write.py > "$out/test.py"
docker run -d --user "$(id -u):$(id -g)" --name "$name-api" --network container:"$name" -e BROWSER=1 \
 -v "$PWD/app/admin_r32:/srv:ro" -v "$PWD/app/admin_r33:/writer:ro" -v "$PWD/app/fish_knowledge:/models:ro" \
 -v "$PWD/scripts/gcp_r33:/tools:ro" -v "$PWD/scripts/gcp_r35:/lab:ro" -v "$out:/checks:ro" \
 -v "$media:/preview:ro" -v "$PWD/$kit/assets.csv:/assets.csv:ro" -v "$PWD/$kit/slots.csv:/slots.csv:ro" \
 yujian-r33-read:local python /checks/test.py
for i in {1..45}; do
 if curl -s http://127.0.0.1:"$port"/ >/dev/null; then break; fi
 test "$(docker inspect -f '{{.State.Running}}' "$name-api")" = true || { docker logs "$name-api" | tail; exit 1; }
 sleep 1
done
sed -e "s/8183/$port/g" -e '/^    q = new/,$d' -e '/headers = a.all_headers()/a\    if "write" in a.url and headers.get("origin")==origin: headers["sec-fetch-site"]="same-origin"' scripts/gcp_r32/web/browser_check.py > "$out/browser.py"
if [[ ${1:-} == --navigation-only ]]; then sed -i '/p.on("dialog", lambda d: d.accept())/d' "$out/browser.py"; fi
check=check
if [[ ${1:-} == --media-only ]]; then check=media; fi
if [[ ${1:-} == --navigation-only ]]; then check=navigation; fi
if [[ ${1:-} == --batch-only ]]; then check=batch; fi
cat "scripts/gcp_r35/$check.py.inc" >> "$out/browser.py"
python3 "$out/browser.py" "$out" "$media" "$@"
