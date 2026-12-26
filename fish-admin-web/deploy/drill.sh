#!/usr/bin/env bash
set -euo pipefail
umask 077
mkdir -p .lab
export root=$(mktemp -d "$PWD/.lab/nginx.XXXXXX")
export port=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])')
mkdir "$root/logs"
for v in A B; do bash deploy/prepare.sh "$root" "$v" --apply; done
bash deploy/rollback.sh "$root" A --apply
secret=$(openssl rand -hex 18)
printf 'local:%s\n' "$(printf '%s' "$secret"|openssl passwd -apr1 -stdin)" > "$root/users"
printf 'user = "local:%s"\n' "$secret" > "$root/curl.conf"
echo "auth_basic lab; auth_basic_user_file $root/users;" > "$root/access"
sed "s|@MOUNT@|$root|g;s|@ACCESS@|$root/access|g" deploy/fish.conf > "$root/site"
cat > "$root/nginx.conf" <<END
worker_processes 1;
pid nginx.pid;
error_log stderr;
events { worker_connections 64; }
http {
 access_log off;
 types { text/html html; text/css css; application/javascript js; }
 client_body_temp_path body;
 proxy_temp_path proxy;
 fastcgi_temp_path fastcgi;
 uwsgi_temp_path uwsgi;
 scgi_temp_path scgi;
 server {
 listen 127.0.0.1:$port;
 include $root/site;
 location /api/ { return 200 old-api; }
 location / { return 200 welcome; }
 }
}
END
nginx -p "$root/" -c nginx.conf -e stderr -t
nginx -p "$root/" -c nginx.conf -e stderr -g 'daemon off;' &
pid=$!
trap 'kill -QUIT "$pid" 2>/dev/null || true; wait "$pid" || true; unlink "$root/curl.conf"; unlink "$root/users"' EXIT
sleep .3
kill -0 "$pid"
bash deploy/accept.sh --lab
