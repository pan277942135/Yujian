#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -f .lab/env ]]; then source .lab/env; fi
name=fish-admin-v11
url=http://127.0.0.1:4177/api/lab/list
case ${1:-status} in
start)
 if ! tmux has-session -t "=$name" 2>/dev/null; then
   node_modules/.bin/vite build --config preview.config.ts
   tmux new-session -d -s "$name" -c "$PWD" "exec $(command -v node) node_modules/vite/bin/vite.js preview --config preview.config.ts >.lab/service.log 2>&1"
 fi
 for _ in {1..30}; do
   tmux has-session -t "=$name" || { tail .lab/service.log; exit 1; }
   curl -fsS --noproxy '*' "$url" >/dev/null 2>&1 && break
   sleep .5
 done
 bash preview/service.sh status;;
status)
 tmux list-panes -t "=$name" -F '#{session_name} pid=#{pane_pid}'
 curl --max-time 5 --noproxy '*' -fsS "$url" | node -e 'let s="";process.stdin.on("data",x=>s+=x).on("end",()=>{const n=JSON.parse(s).length;console.log(n,"species");if(n!==20)process.exit(1)})';;
stop) tmux kill-session -t "=$name";;
*) exit 2;;
esac
