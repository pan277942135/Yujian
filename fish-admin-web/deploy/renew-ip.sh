#!/usr/bin/env bash
# Run on the certificate host only. Requires the parent of current/ mounted
# read-only in nginx and a previously installed trusted certificate.
set -euo pipefail
umask 077
ip=81.71.1.11
root=/srv/yujian/fish-admin/tls
live=/etc/letsencrypt/live/$ip
case ${1:-} in
 --apply|--check|--rehearse) ;;
 *) echo "dry run: $ip, $live -> $root/current; no issuance or changes"; exit 0;;
esac
alert(){
 logger -p daemon.err -t fish-admin-tls -- "$1" || true
 echo "$1" >&2
 if [[ -x /etc/yujian-fish/notify-tls ]]; then /etc/yujian-fish/notify-tls "$1" || echo "notification failed" >&2; fi
}
check_cert(){
 local dir=$1
 openssl x509 -in "$dir/cert.pem" -noout -checkend 172800 &&
 openssl verify -purpose sslserver -verify_ip "$ip" -untrusted "$dir/chain.pem" "$dir/cert.pem" &&
 cmp <(openssl x509 -in "$dir/cert.pem" -noout -pubkey) <(openssl pkey -in "$dir/privkey.pem" -pubout) &&
 cmp "$dir/fullchain.pem" <(cat "$dir/cert.pem" "$dir/chain.pem")
}
switch_link(){
 ln -s "$1" "$root/.next-$$" && mv -Tf "$root/.next-$$" "$root/current"
}
reload(){
 docker exec nginx-gateway nginx -t && docker exec nginx-gateway nginx -s reload
}
probe(){
 local actual
 actual=$(timeout 12 openssl s_client -connect "$ip:443" -noservername -verify_ip "$ip" -verify_return_error </dev/null 2>/dev/null | openssl x509 -noout -fingerprint -sha256) &&
 test "$actual" = "$(openssl x509 -in "$root/current/cert.pem" -noout -fingerprint -sha256)" &&
 curl --max-time 10 --fail --silent --show-error --output /dev/null "https://$ip/health"
}
changed=0
finish(){
 local status=$?
 trap - EXIT
 if ((status!=0));then
   if ((changed));then
     if switch_link "$prior" && reload && sleep 2 && probe;then
       alert "IP certificate activation failed; previous certificate restored"
     else alert "CRITICAL: inspect nginx-gateway and restore $prior immediately";fi
   else alert "IP renewal or certificate health check failed; inspect gateway";fi
 fi
 exit "$status"
}
trap finish EXIT
if [[ $1 == --check ]]; then check_cert "$root/current"; probe; exit; fi
exec 9>"$root/.renew.lock"
flock -n 9 || exit 0
prior=$(readlink "$root/current")
[[ $prior =~ ^releases/[a-zA-Z0-9_-]+$ && -d $root/$prior ]]
if [[ $1 == --rehearse ]]; then
 certbot renew --cert-name "$ip" --dry-run --no-directory-hooks
 exit
fi
test -x /etc/yujian-fish/notify-tls
certbot renew --cert-name "$ip" --quiet --no-directory-hooks
check_cert "$live"
if cmp -s "$live/fullchain.pem" "$root/current/fullchain.pem"; then probe; exit; fi
dir=$(mktemp -d "$root/releases/tls_XXXXXXXX")
for f in cert chain fullchain privkey; do install -m 600 "$live/$f.pem" "$dir/$f.pem";done
check_cert "$dir"
changed=1
switch_link "releases/${dir##*/}"
reload
sleep 2
probe
changed=0
