#!/usr/bin/env bash
# Run from a Yujian checkout. Separate repositories keep .git writes inside approved workspaces.
set -Eeuo pipefail
umask 077
stage=INIT
trap 'rc=$?; printf "R37_STOP stage=%s line=%s rc=%s\n" "$stage" "$LINENO" "$rc" >&2; exit "$rc"' ERR
step() {
  stage=$1
  printf 'R37 %s  %s\n' "$1" "$2"
}
step INIT "启动双仓工作区，保留已有进度"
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
remote_branch() {
  local rc
  if git -C "$1" ls-remote --exit-code origin "refs/heads/$2" >/dev/null; then
    return 0
  else
    rc=$?
    if [[ $rc == 2 ]]; then return 1; fi
    echo "R37_STOP stage=$stage remote=$2 rc=$rc" >&2
    exit "$rc"
  fi
}
fetch_tracking() {
  # --local seeds origin/* from the seed's local heads, which can diverge from GitHub.
  # Replace only this checkout's remote-tracking ref, never a working branch or remote head.
  local repo_dir="$1" name="$2" ref="refs/remotes/origin/$2"
  if git -C "$repo_dir" symbolic-ref -q "$ref" >/dev/null; then
    echo "R37_STOP 非常规跟踪引用 $ref，已保留工作区" >&2
    return 4
  fi
  git -C "$repo_dir" fetch --no-tags --no-recurse-submodules --refmap= origin "+refs/heads/$name:$ref"
}
prepare() {
  local dst="$1" repo="$2" branch="$3" base="$4" seed="$5" url tmp
  url="https://github.com/pan277942135/$repo.git"
  step "$repo.prepare" "$branch"
  if [[ ! -e "$dst" ]]; then
    tmp=$(mktemp -d "$P/.new.XXXXXX")
    if origin_ok "$seed" "$repo"; then
      url=$(git -C "$seed" remote get-url origin)
      step "$repo.clone" "复用本地对象"
      git clone --local --no-checkout "$seed" "$tmp"
      git -C "$tmp" remote set-url origin "$url"
    else
      step "$repo.clone" "从 GitHub 取得 $base"
      git clone --filter=blob:none --no-checkout --single-branch --branch "$base" "$url" "$tmp"
    fi
    step "$repo.fetch" "同步 main 和任务分支"
    fetch_tracking "$tmp" "main"
    if remote_branch "$tmp" "$branch"; then
      fetch_tracking "$tmp" "$branch"
      base="$branch"
    elif [[ "$base" != main ]]; then
      echo "无法取得统一后台分支"; exit 3
    fi
    step "$repo.checkout" "检出 $branch，首次下载资源可能需要几分钟"
    if [[ "$repo" == Yujian_App_Aistudio ]]; then
      echo "R37 Android 精简检出，保留 Gradle、业务模块和工具，跳过设计图库"
      df -h "$P"
      df -i "$P"
      git -C "$tmp" sparse-checkout set --cone --no-sparse-index \
        app application-core recognition-domain recognition-runtime waterlight-renderer \
        recognition-ui recognition-result-components recognition-result-ui magictouch-runtime \
        gradle buildSrc build-logic scripts tools .github
    fi
    git -C "$tmp" switch -C "$branch" --no-track "refs/remotes/origin/$base"
    mv -T "$tmp" "$dst"
  else
    origin_ok "$dst" "$repo" && [[ $(git -C "$dst" branch --show-current) == "$branch" ]] || {
      echo "已有目录归属不同，保留原工作区 $dst"; exit 4; }
    step "$repo.fetch" "复用已有目录，检查可快进提交"
    fetch_tracking "$dst" "main"
    if remote_branch "$dst" "$branch"; then
      fetch_tracking "$dst" "$branch"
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
step KIT "校验 R3.7 资源"
cd "$D"
sha256sum --quiet -c SHA256SUMS
python3 -B kit.py check
cd "$P/backend"
step EVIDENCE "准备资源包和验收断点"
export ANDROID_ROOT="$P/android" R37_EVIDENCE="$E"
bundle="$E/Yujian_R37_Kit-$(git rev-parse --short=12 HEAD).zip"
if [[ ! -s "$bundle" ]]; then
  git archive --format=zip -o "$bundle.tmp" "HEAD:$D"
  mv "$bundle.tmp" "$bundle"
fi
python3 -B "$D/kit.py" init "$E"
for d in "$PWD" "$ANDROID_ROOT"; do git -C "$d" --no-pager log -1 --oneline; done
if [[ "${R37_PREPARE_ONLY:-}" == 1 ]]; then echo R37_PREPARE_ONLY_DONE; exit 0; fi
if command -v yj-power >/dev/null; then yj-power heartbeat || true; fi
step CODEX "即将启动 Codex，工作区 $PWD"
command -v codex >/dev/null || { echo "R37_STOP 找不到 codex"; exit 127; }
prompt=$(cat "$D/START.md")
[[ -n "$prompt" ]] || { echo "R37_STOP START.md 为空"; exit 5; }
exec codex --sandbox workspace-write --ask-for-approval on-request --add-dir "$ANDROID_ROOT" --add-dir "$E" "$prompt
合同目录 $D，当前目录为后端，Android 工作区 $ANDROID_ROOT，私有证据 $E。先读已有断点并直接实施，禁止清理其他任务。"
