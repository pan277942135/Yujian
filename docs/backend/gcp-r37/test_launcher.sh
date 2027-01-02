#!/usr/bin/env bash
# Local-only regression: divergent seed, existing Android checkout and a local-only edit.
set -euo pipefail
umask 077
kit="$(cd "$(dirname "$0")" && pwd)"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
export HOME="$scratch" GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_ALLOW_PROTOCOL=file
export GIT_AUTHOR_NAME=fixture GIT_AUTHOR_EMAIL=fixture@example.invalid
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
export R37_PREPARE_ONLY=1 ANDROID_ROOT="$HOME/android-seed"
unset GIT_DIR GIT_INDEX_FILE GIT_WORK_TREE GIT_COMMON_DIR
cd "$HOME"
for r in Yujian Yujian_App_Aistudio; do
  git init -q -b main "$r.git"
  git -C "$r.git" commit --allow-empty -qm base
done
git -C Yujian.git switch -qc codex/unified-admin
mkdir -p Yujian.git/docs/backend
cp -R "$kit" Yujian.git/docs/backend/gcp-r37
git -C Yujian.git add docs
git -C Yujian.git commit -qm kit
git clone -q -b main "file://$HOME/Yujian.git" backend-seed
remote="$HOME/Yujian_App_Aistudio.git"
git clone -q "file://$remote" "$ANDROID_ROOT"
git -C "$ANDROID_ROOT" commit -qm unpublished --allow-empty
seed_sha=$(git -C "$ANDROID_ROOT" rev-parse HEAD)
mkdir -p "$remote/design/pages" "$remote/app/src"
touch "$remote/design/pages/not-needed.png" "$remote/app/src/needed.kt"
git -C "$remote" add design app
git -C "$remote" commit -qm upstream --allow-empty
upstream_sha=$(git -C "$remote" rev-parse HEAD)
# Replace only the allowlisted origin for the temporary launcher, keeping the kit intact.
python3 - "$kit/start.sh" "$HOME/launch.sh" <<'PY'
import os,sys
from pathlib import Path
Path(sys.argv[2]).write_text(Path(sys.argv[1]).read_text().replace("https://github.com/pan277942135/",Path(os.environ['HOME']).as_uri()+"/"))
PY
cd "$HOME/backend-seed"
bash "$HOME/launch.sh"
dst="$HOME/yujian-r37/android"
test -f "$dst/app/src/needed.kt"
test ! -e "$dst/design/pages/not-needed.png"
test "$(git -C "$dst" rev-parse HEAD)" = "$upstream_sha"
test "$(git -C "$dst" branch --show-current)" = codex/r37-mobile
test "$(git -C "$dst" rev-parse main)" = "$seed_sha"
git -C "$dst" commit -qm pending --allow-empty
pending=$(git -C "$dst" rev-parse HEAD)
echo keep > "$dst/pending.txt"
git -C "$dst" update-ref refs/remotes/origin/main "$seed_sha"
git -C "$remote" branch codex/r37-mobile main
bash "$HOME/launch.sh"
test "$(git -C "$dst" rev-parse HEAD)" = "$pending"
test "$(git -C "$dst" rev-parse origin/main)" = "$upstream_sha"
test "$(cat "$dst/pending.txt")" = keep
test "$(git -C "$ANDROID_ROOT" rev-parse HEAD)" = "$seed_sha"
test "$(git -C "$remote" rev-parse main)" = "$upstream_sha"
test "$(git -C "$remote" rev-parse codex/r37-mobile)" = "$upstream_sha"
echo R37_DIVERGED_SEED_AND_RESUME_OK
