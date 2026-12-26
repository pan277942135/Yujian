#!/usr/bin/env bash
# Read-only. Run on the approved host only after verifying service names.
set -euo pipefail
[[ ${1:-} == --inspect ]] || { echo 'dry-run: inspect nginx-gateway, fish-server and exported spec'; exit 0; }
date -u
df -h /
free -h
for name in nginx-gateway fish-server; do
 docker inspect --format '{{.Name}} {{.Image}} {{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}} {{.HostConfig.RestartPolicy.Name}} {{index .Config.Labels "com.docker.compose.project.config_files"}}' "$name"
 docker inspect --format '{{range .Mounts}}{{.Source}} -> {{.Destination}} rw={{.RW}} {{end}} {{range $name,$v := .NetworkSettings.Networks}}{{$name}} {{end}}' "$name"
 docker port "$name"
done
docker exec nginx-gateway nginx -t
docker exec nginx-gateway nginx -T 2>/dev/null | awk '$1 ~ /^(listen|server_name|location|ssl_certificate|root|alias|client_max_body_size|expires)$/ {print $1,$2,$3}'
if [[ -r /root/Yujian_Fish_Server_OpenAPI.json ]]; then sha256sum /root/Yujian_Fish_Server_OpenAPI.json; fi
