#!/usr/bin/env bash
# Run from a Yujian checkout. Separate repositories keep .git writes inside approved workspaces.
set -euo pipefail
umask 077
P="$HOME/yujian-r37"
E="$HOME/yujian-backend/evidence/gcp-r37"
mkdir -p "$P" "$E"
exec 9>"$E/launch.lock"
flock -n 9 || { echo "R37 正在运行，请回到原窗口"; exit 75; }
origin_ok() {
  local url
  url=$(git -C "$1" remote get-url origin 2>/dev/null) || return 1
  url=${url%.git}
  case "$url" in "https://github.com/pan277942135/$2"|"git@github.com:pan277942135/$2"|"ssh://git@github.com/pan277942135/$2") return 0;; *) return 1;; esac
}
prepare() {
  local dst="$1" repo="$2" branch="$3" base="$4" seed="$5" url tmp
  url="https://github.com/pan277942135/$repo.git"
  if [[ ! -e "$dst" ]]; then
    tmp=$(mktemp -d "$P/.new.XXXXXX")
    if origin_ok "$seed" "$repo"; then
      url=$(git -C "$seed" remote get-url origin)
      git clone -q --local --no-checkout "$seed" "$tmp"
      git -C "$tmp" remote set-url origin "$url"
    else
      git clone -q --filter=blob:none --no-checkout --single-branch --branch "$base" "$url" "$tmp"
    fi
    git -C "$tmp" fetch -q origin "refs/heads/main:refs/remotes/origin/main"
    if [[ "$branch" != main ]] && git -C "$tmp" ls-remote --exit-code origin "refs/heads/$branch" >/dev/null; then
      git -C "$tmp" fetch -q origin "refs/heads/$branch:refs/remotes/origin/$branch"
      base="$branch"
    elif [[ "$base" != main ]]; then
      echo "无法取得统一后台分支"; exit 3
    fi
    git -C "$tmp" switch -q -C "$branch" --no-track "refs/remotes/origin/$base"
    mv -T "$tmp" "$dst"
  else
    origin_ok "$dst" "$repo" && [[ $(git -C "$dst" branch --show-current) == "$branch" ]] || {
      echo "已有目录归属不同，保留原工作区 $dst"; exit 4; }
    git -C "$dst" fetch -q origin "refs/heads/main:refs/remotes/origin/main"
    if git -C "$dst" ls-remote --exit-code origin "refs/heads/$branch" >/dev/null; then
      git -C "$dst" fetch -q origin "refs/heads/$branch:refs/remotes/origin/$branch"
      if [[ -z $(git -C "$dst" status --porcelain) ]] && git -C "$dst" merge-base --is-ancestor HEAD "origin/$branch"; then
        git -C "$dst" merge --ff-only -q "origin/$branch"
      else
        echo "保留本地进度，Codex 处理差量 $branch"
      fi
    fi
  fi
}
prepare "$P/backend" Yujian codex/unified-admin codex/unified-admin "$PWD"
prepare "$P/android" Yujian_App_Aistudio codex/r37-mobile main "${ANDROID_ROOT:-$HOME/yujian/src}"
cd "$P/backend"
D=docs/backend/gcp-r37
(cd "$D" && sha256sum --quiet -c SHA256SUMS && python3 -B kit.py check)
export ANDROID_ROOT="$P/android" R37_EVIDENCE="$E"
bundle="$E/Yujian_R37_Kit-$(git rev-parse --short=12 HEAD).zip"
if [[ ! -s "$bundle" ]]; then
  git archive --format=zip -o "$bundle.tmp" "HEAD:$D"
  mv "$bundle.tmp" "$bundle"
fi
python3 -B "$D/kit.py" init "$E"
for d in "$PWD" "$ANDROID_ROOT"; do git -C "$d" log -1 --oneline; done
if [[ "${R37_PREPARE_ONLY:-}" == 1 ]]; then exit 0; fi
if command -v yj-power >/dev/null; then yj-power heartbeat || true; fi
exec codex --add-dir "$ANDROID_ROOT" --add-dir "$E" "$(cat "$D/START.md")
合同目录 $D，当前目录为后端，Android 工作区 $ANDROID_ROOT，私有证据 $E。先读已有断点并直接实施，禁止清理其他任务。"
