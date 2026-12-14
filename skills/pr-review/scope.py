"""Print filtered before/after tree IDs and excluded path count."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def git(*args, data=b"", **kwargs):
    return subprocess.run(["git", *args], input=data, stdout=subprocess.PIPE,
                          check=True, **kwargs).stdout.rstrip(b"\n")


def paths(*args):
    return set(git(*args).split(b"\0")) - {b""}


def packed(names):
    return b"".join(name + b"\0" for name in sorted(names))


def excluded(names, tmp):
    rules = Path(".prreviewignore")
    if not rules.exists() or not names:
        return set()
    # Isolate review rules from project .gitignore and global excludes.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    git("init", "-q", "--template=", cwd=tmp, env=env)
    (tmp / ".gitignore").write_bytes(rules.read_bytes())
    result = subprocess.run(
        ["git", "-c", "core.excludesFile=" + os.devnull, "check-ignore",
         "--no-index", "-z", "--stdin"], input=packed(names), cwd=tmp,
        env=env, stdout=subprocess.PIPE)
    if result.returncode not in (0, 1):
        result.check_returncode()
    return set(result.stdout.split(b"\0")) - {b""}


def commit(ref):
    return git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode()


def snapshot(scope, tmp):
    work = not scope
    if work:
        if subprocess.run(["git", "rev-parse", "--verify", "-q", "HEAD"],
                          stdout=subprocess.DEVNULL).returncode:
            git("symbolic-ref", "HEAD")
            base = git("mktree").decode()
        else:
            base = commit("HEAD")
        if git("ls-files", "-u"):
            sys.exit("Resolve index conflicts before review")
        candidates = paths("ls-files", "-z", "--cached", "--others", "--exclude-standard")
        if any(p.endswith(b"/") for p in candidates):
            sys.exit("Nested untracked repository found. Review a commit range instead.")
        if any(line.startswith(b"S ") for line in git("ls-files", "-tz").split(b"\0")):
            sys.exit("Sparse checkout detected. Review a commit range instead.")
    else:
        sep = "..." if "..." in scope else ".."
        left, right = scope.split(sep, 1)
        base, tip = commit(left or "HEAD"), commit(right or "HEAD")
        if sep == "...":
            base = git("merge-base", base, tip).decode()
        candidates = paths("ls-tree", "-rz", "--name-only", tip)

    original = paths("ls-tree", "-rz", "--name-only", base)
    skip = excluded(original | candidates, tmp)
    env = dict(os.environ, GIT_INDEX_FILE=str(tmp / "review-index"))

    def filtered(tree):
        git("read-tree", tree, env=env)
        git("update-index", "--force-remove", "-z", "--stdin",
            data=packed(skip), env=env)
        return git("write-tree", env=env).decode()

    before = filtered(base)
    if work:
        # Only approved names reach the content-reading step.
        git("update-index", "--force-remove", "-z", "--stdin",
            data=packed(original - candidates - skip), env=env)
        git("update-index", "--add", "--remove", "-z", "--stdin",
            data=packed(candidates - skip), env=env)
        after = git("write-tree", env=env).decode()
    else:
        after = filtered(tip)
    print(before, after, len(skip))


if __name__ == "__main__":
    if sys.version_info < (3, 11):
        sys.exit("pr-review requires Python 3.11 or newer")
    if git("rev-parse", "--show-prefix") or len(sys.argv) > 2:
        sys.exit("Run from repository root: python3 scope.py [A..B | A...B]")
    with tempfile.TemporaryDirectory() as directory:
        snapshot(sys.argv[1] if len(sys.argv) == 2 else "", Path(directory))
