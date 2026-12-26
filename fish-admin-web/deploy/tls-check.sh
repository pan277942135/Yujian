#!/usr/bin/env bash
# Strict external check for the IP candidate. No credentials or trust overrides.
set -euo pipefail
ip=81.71.1.11
echo "UTC $(date -u +%FT%TZ)"
leaf=$(timeout 10 openssl s_client -connect "$ip:443" -noservername </dev/null 2>/dev/null | openssl x509)
printf '%s\n' "$leaf" | openssl x509 -noout -dates -fingerprint -sha256 -ext subjectAltName
printf '%s\n' "$leaf" | openssl x509 -noout -checkend 172800 || { echo "ALERT expiry under 48h"; exit 2; }
timeout 10 openssl s_client -connect "$ip:443" -noservername -verify_return_error -verify_ip "$ip" </dev/null >/dev/null
for path in / /health /api/v1/fish/species /fish-admin/; do
 code=$(curl -sS --max-time 12 -o /dev/null -w '%{response_code}' "https://$ip$path")
 echo "$path $code"
 test "$code" = 200
done
