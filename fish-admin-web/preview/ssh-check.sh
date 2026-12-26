#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source .lab/env
umask 077
d=$(mktemp -d "$PWD/.lab/ssh-test.XXXXXX")
mkdir -p .lab/v11
cleanup(){
 if [[ -n ${client:-} ]]; then kill "$client" 2>/dev/null || true; fi
 if [[ -n ${daemon:-} ]]; then kill "$daemon" 2>/dev/null || true; fi
 for file in client host; do if [[ -f "$d/$file" ]];then unlink "$d/$file";fi; done
}
trap cleanup EXIT
for key in host client; do ssh-keygen -q -N '' -t ed25519 -f "$d/$key"; done
cat >"$d/config" <<END
Port 22271
ListenAddress 127.0.0.1
HostKey $d/host
PidFile $d/pid
AuthorizedKeysFile $d/client.pub
AuthenticationMethods publickey
PasswordAuthentication no
KbdInteractiveAuthentication no
AllowUsers $(id -un)
AllowTcpForwarding local
PermitOpen 127.0.0.1:14178
ForceCommand cd "$PWD" && exec "$PWD/.lab/package/bin/node" preview/gateway.mjs localhost:18081
END
echo "[127.0.0.1]:22271 $(cat "$d/host.pub")" > "$d/known"
/usr/sbin/sshd -D -e -f "$d/config" & daemon=$!
sleep .5
kill -0 "$daemon"
ssh -F /dev/null -tt -p 22271 -i "$d/client" -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$d/known" -o ExitOnForwardFailure=yes -L 127.0.0.1:18081:127.0.0.1:14178 127.0.0.1 true </dev/null & client=$!
for i in {1..25}; do
 sleep .3
 kill -0 "$client"
 curl --noproxy '*' -fsS http://localhost:18081/api/lab/list >/dev/null 2>&1 && break
done
curl --noproxy '*' -fsS http://localhost:18081/api/lab/list >/dev/null
node preview/check.mjs
