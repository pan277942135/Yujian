#!/usr/bin/env bash
# Owner-run enrollment for a seven-day staging and discovery account.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/bin
umask 077
u=fishr2
h=/home/fishr2
helper=/usr/local/sbin/yujian-fishr2
rule=/etc/sudoers.d/yujian-fishr2
key=${1:-}
[[ "$key" =~ ^ssh-ed25519\ [A-Za-z0-9+/]{68}$ ]] || { echo 'Expected an Ed25519 public key without comment';exit 2; }
tmp=$(mktemp -d)
trap 'rm -f -- "$tmp/auth" "$tmp/rule" "$tmp/helper"; rmdir "$tmp"' EXIT
echo "restrict $key fish-admin-r2" >"$tmp/auth"
ssh-keygen -l -f "$tmp/auth"
cat > "$tmp/helper" <<'REPORT'
#!/bin/bash
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/bin
cd /
case ${1:-} in
 spec)
  f=/root/Yujian_Fish_Server_OpenAPI.json
  test -f "$f" && test ! -L "$f" && cat "$f";;
 info)
  date -u; df -h /; free -h
  docker ps --format '{{.Names}} {{.Status}}' | grep -Ei 'nginx-gateway|fish-server|mysql|redis|rustfs' || true
  for n in nginx-gateway fish-server; do
    docker inspect --format '{{.Name}} {{.Image}} {{.Config.Image}} {{.HostConfig.RestartPolicy.Name}} {{index .Config.Labels "com.docker.compose.project.config_files"}} {{index .Config.Labels "org.opencontainers.image.revision"}} {{range .Mounts}}{{.Source}} -> {{.Destination}} rw={{.RW}} {{end}}' "$n"
    docker port "$n"
  done
  docker exec nginx-gateway nginx -t
  docker exec nginx-gateway nginx -T 2>/dev/null | awk '$1 ~ /^(listen|server_name|location|ssl_certificate|root|alias|client_max_body_size|expires)$/ {print $1,$2,$3}'
  if [ -f /root/Yujian_Fish_Server_OpenAPI.json ];then sha256sum /root/Yujian_Fish_Server_OpenAPI.json;fi;;
 *) exit 2;;
esac
REPORT
bash -n "$tmp/helper"
echo "$u ALL=(root) NOPASSWD: $helper info, $helper spec" >"$tmp/rule"
if [[ ${2:-} != --apply ]]; then echo 'Dry run only';exit 0;fi
[[ $(id -u) == 0 ]]
for c in sudo visudo docker useradd;do command -v "$c" >/dev/null || { echo "Missing $c";exit 1; };done
if id "$u" >/dev/null 2>&1; then
 if [[ $(getent passwd "$u" |cut -d: -f6) == "$h" && -f "$helper" && -f "$rule" ]] && cmp -s "$tmp/auth" "$h/.ssh/authorized_keys" && cmp -s "$tmp/rule" "$rule"; then
  sudo -u "$u" sudo -n -l >/dev/null
  echo FISH_R2_READY;exit 0
 fi
 echo 'Existing account differs. No change.';exit 1
fi
for f in "$h" "$helper" "$rule";do [[ ! -L $f && ! -e $f ]] || exit 1;done
test -d /etc/sudoers.d
visudo -cf "$tmp/rule"
useradd -m -d "$h" -s /bin/bash -e "$(date -u -d '+7 days' +%F)" "$u"
group=$(id -gn "$u")
# Keep key registration root controlled. The only user-writable workspace
# provided by this script is stage, not the sudo helper or its arguments.
chown root:root "$h"
chmod 755 "$h"
install -d -m 700 -o "$u" -g "$group" "$h/stage"
install -d -m 755 -o root -g root "$h/.ssh"
install -o root -g root -m 644 "$tmp/auth" "$h/.ssh/authorized_keys"
test -d /usr/local/sbin || install -d -m 755 /usr/local/sbin
install -o root -g root -m 755 "$tmp/helper" "$helper"
install -o root -g root -m 440 "$tmp/rule" "$rule"
if command -v restorecon >/dev/null;then restorecon -RF "$h/.ssh";fi
sudo -u "$u" sudo -n -l >/dev/null
echo FISH_R2_READY
