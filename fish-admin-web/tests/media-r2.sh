#!/usr/bin/env bash
set -euo pipefail
mkdir -p .lab
root=$(mktemp -d "$PWD/.lab/media.XXXXXXXX")
mkdir "$root/logs"
port=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])')
echo '["http://81.71.1.11:9001/fish-public/fixture/03_ecology.png"]' > "$root/in"
python3 deploy/media-map.py "$root/in" "$root/map" > "$root/locations"
echo '["http://example.invalid/other"]' > "$root/invalid"
if python3 deploy/media-map.py "$root/invalid" "$root/bad";then exit 1;fi
# Replace the one literal upstream for this isolated routing fixture.
sed -i "s|http://81.71.1.11:9001|http://127.0.0.1:$port|g" "$root/locations"
if grep -F '81.71.1.11' "$root/locations";then exit 1;fi
cat >"$root/nginx.conf" <<END
worker_processes 1;
pid nginx.pid;
error_log stderr;
events {worker_connections 20;}
http {
 access_log off;
 client_body_temp_path body;
 proxy_temp_path proxy;
 fastcgi_temp_path fastcgi;
 uwsgi_temp_path uwsgi;
 scgi_temp_path scgi;
 server {
 listen 127.0.0.1:$port;
 include $root/locations;
 location = /fish-public/fixture/03_ecology.png {
 if (\$http_authorization) {return 400;}
 if (\$http_cookie) {return 400;}
 add_header Set-Cookie "test=yes";
 return 200 fixture;
 }
 location / {return 404;}
 }
}
END
nginx -p "$root/" -c nginx.conf -e stderr -t
nginx -p "$root/" -c nginx.conf -e stderr -g 'daemon off;' &
pid=$!
trap 'kill -QUIT "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
sleep .3
kill -0 "$pid"
path=$(python3 -c 'import json,sys;print(next(iter(json.load(open(sys.argv[1])).values())))' "$root/map")
url=http://127.0.0.1:$port$path
test "$(curl -fsS -D "$root/out" -H 'Cookie: fixture' -H 'Authorization: fixture' "$url")" = fixture
if grep -qi set-cookie "$root/out";then exit 1;fi
test "$(curl -s -o /dev/null -w '%{http_code}' -X POST "$url")" = 403
test "$(curl -s -o /dev/null -w '%{http_code}' "$url-extra")" = 404
echo "PASS fixed proxy, credential stripping, POST denied, unknown path refused"
