"""只读检查相对 origin/main 的提交、暂存、工作区和未跟踪路径。"""
import os, subprocess, sys
from pathlib import Path

def git(*args):
    return subprocess.check_output(["git", *args])

def allowed(path):
    return path.startswith(("app/admin_r32/", "scripts/gcp_r32/", "tests/test_r32_", "docs/backend/gcp-r32/"))

if __name__ == "__main__":
    root = Path(git("rev-parse", "--show-toplevel").decode().strip()).resolve()
    if root != (Path.home() / "yujian-gcp-r32").resolve() or not (root / ".git").is_dir():
        sys.exit("STOP independent clone required")
    os.chdir(root)
    if git("branch", "--show-current").strip() != b"main":
        sys.exit("STOP main required")
    files = set()
    for cmd in [("diff", "--name-only", "--no-renames", "-z", "origin/main...HEAD"),
                ("diff", "--cached", "--name-only", "--no-renames", "-z"),
                ("diff", "--name-only", "--no-renames", "-z"),
                ("ls-files", "--others", "--exclude-standard", "-z")]:
        files.update(os.fsdecode(p) for p in git(*cmd).split(b"\0") if p)
    bad = sorted(p for p in files if not allowed(p) or Path(p).is_symlink())
    if bad:
        sys.exit("STOP outside R3.2 scope or symlink: " + repr(bad))
    print("R32_PATH_CHECK_OK", len(files))
