#!/bin/bash
set -euo pipefail
test "$(docker image inspect yujian-r33-read:local --format '{{.Id}}')" = sha256:daaf062d8113ce32a9e27cb5d4b4efe6b2767f3c4d7ab2bf18c2dac0bc2b6bb7
for target in web writer; do
 if [[ $target == web ]]; then
   dir=app/admin_r32
   files=(reader.py index.html ui.js style.css web/{main.py,bridge.py,session.js,login.html,login.css,login.js})
   base=/srv
 else
   dir=app/admin_r33
   files=(writer.py core.py library35.py)
   base=/writer
 fi
 tag=yujian-r35-$target:lab
 tar cf - scripts/gcp_r35/$target.Dockerfile "${files[@]/#/$dir/}" | docker build --network none -f scripts/gcp_r35/$target.Dockerfile -t "$tag" -
 docker image inspect "$tag" --format '{{.Id}}'
 (cd "$dir"; sha256sum "${files[@]}") | docker run --rm -i --network none -w "$base" --entrypoint sha256sum "$tag" -c -
done
