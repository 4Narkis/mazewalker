"""sync_git.py – the "Git remote" sync way: the encrypted vault lives in any Git repo (Gitea, GitHub, …).

Own branch (0.8.1): the vault sits alone on the branch "mazewalker-sync", whose history has nothing in
common with your other branches. So an existing repo (dotfiles, an "arch" repo …) works: your main
branch, your files and your history are never touched; `git pull` on main doesn't even see it.

Does:      keep a private cache clone, fetch the vault file, commit + push a new one. Uses your system
           git and its login (SSH key / ssh-agent / credential helper) – MazeWalker stores no Git password.
Does NOT:  merge (sync.py does that per item), see what's inside (the file is already encrypted),
           touch any of your own clones.
Called by: mazewalker.py (via sync.sync_once), tests/test_sync_git.py (real git against a local bare repo).
What the Git host can see: that a file changed, when, and its size. Nothing else.
"""
from __future__ import annotations

import os, shutil, subprocess

from sync import SyncError

# ╔══════════════════════════════════════════════════════════════════╗
# ║  CHANGE HERE – nothing else in this file                         ║
# ╚══════════════════════════════════════════════════════════════════╝
# Private working copy (ours, not user data – may be deleted any time, it's rebuilt from the remote).
CACHE_DIR = "~/.local/share/mazewalker/sync-git"
DEFAULT_BRANCH = "mazewalker-sync"   # 0.8.0 used "main" – a sync set up with 0.8.0 keeps its branch (sync.json)
GIT_TIMEOUT_S = 60
# Commits carry this name instead of yours (nothing personal in the sync repo's history).
COMMIT_NAME, COMMIT_EMAIL = "MazeWalker", "sync@mazewalker.invalid"
# git output → our short code. Checked in this order (lower case).
AUTH_HINTS = ("permission denied", "authentication failed", "could not read username", "terminal prompts disabled",
              "host key verification failed", "invalid username or password", "access denied", "403")
NET_HINTS = ("could not resolve host", "connection refused", "connection timed out", "network is unreachable",
             "no route to host", "operation timed out")
NO_REPO_HINTS = ("repository not found", "does not appear to be a git repository", "not found")
# Push refused for a reason a retry can't fix (Gitea: protected branch, pre-receive hook).
PROTECTED_HINTS = ("protected branch", "is protected", "not allowed to push", "pre-receive hook declined", "hook declined")
CACHE_MARK = "mazewalker-cache"      # file inside the cache's .git – only a folder with it may be wiped
# ════════════════════════════════════════════════════════════════════


def classify(out: str) -> str:
    low = out.lower()
    for code, hints in (("SYNC_PROTECTED", PROTECTED_HINTS), ("SYNC_AUTH", AUTH_HINTS), ("SYNC_NET", NET_HINTS), ("SYNC_NO_REPO", NO_REPO_HINTS)):
        if any(h in low for h in hints):
            return code
    return "SYNC_GIT"


def _default_run(args: list[str], cwd: str, interactive: bool) -> tuple[int, str]:
    """Batch mode: git/ssh never ask (a question would hang the window) → fails with an auth error instead.
    Interactive (s pressed, window suspended): git may ask for your key passphrase in the terminal."""
    env = dict(os.environ)
    if not interactive:
        env["GIT_TERMINAL_PROMPT"] = "0"
        env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    try:
        if interactive:
            p = subprocess.run(["git", *args], cwd=cwd, env=env, timeout=GIT_TIMEOUT_S * 3, stdout=subprocess.PIPE, text=True)
            return p.returncode, p.stdout or ""
        p = subprocess.run(["git", *args], cwd=cwd, env=env, timeout=GIT_TIMEOUT_S, capture_output=True, text=True)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except FileNotFoundError:
        return 127, "git: not found"
    except subprocess.TimeoutExpired:
        return 124, "connection timed out"


class GitWay:
    """One remote + branch. run(args, cwd, interactive) → (rc, output) is injectable for tests."""

    def __init__(self, remote: str, branch: str = DEFAULT_BRANCH, cache: str | None = None, run=None, interactive: bool = False):
        self.remote, self.branch = remote.strip(), (branch or DEFAULT_BRANCH).strip()
        self.cache = os.path.expanduser(cache or os.environ.get("MAZEWALKER_SYNC_CACHE") or CACHE_DIR)
        self.run = run or _default_run
        self.interactive = interactive

    def _git(self, *args: str, ok_codes: tuple[int, ...] = (0,)) -> str:
        rc, out = self.run(list(args), self.cache, self.interactive)
        if rc == 127:
            raise SyncError("SYNC_NO_GIT")
        if rc not in ok_codes:
            raise SyncError(classify(out), "\n".join(out.strip().splitlines()[-3:]))
        return out

    def _fresh(self) -> None:
        """Empty cache = the next commit has no parent → the sync branch shares nothing with your branches.
        Only wipes a folder we made (marker file), never something else at that path."""
        if os.path.exists(os.path.join(self.cache, ".git", CACHE_MARK)):
            shutil.rmtree(self.cache)

    def _prepare(self) -> None:
        """Cache repo pointing at the remote (re-pointed if you changed the address)."""
        os.makedirs(self.cache, exist_ok=True)
        if not os.path.isdir(os.path.join(self.cache, ".git")):
            self._git("init", "-q")
            if os.path.isdir(os.path.join(self.cache, ".git")):
                open(os.path.join(self.cache, ".git", CACHE_MARK), "w").close()
        self._git("remote", "remove", "origin", ok_codes=(0, 2))
        self._git("remote", "add", "origin", self.remote)
        self._git("config", "user.name", COMMIT_NAME)
        self._git("config", "user.email", COMMIT_EMAIL)

    def _fetch_branch(self) -> bool:
        """True if the branch exists on the remote (an empty new repo has none)."""
        out = self._git("ls-remote", "--heads", "origin", f"refs/heads/{self.branch}")
        if not out.strip():
            return False
        self._git("fetch", "-q", "--depth", "1", "origin", self.branch)   # only the newest state – big repos stay fast
        self._git("reset", "-q", "--hard", "FETCH_HEAD")
        return True

    def fetch(self, name: str) -> str | None:
        self._prepare()
        if not self._fetch_branch():
            self._fresh(); self._prepare()         # branch not there yet → start it without any parent
            return None
        path = os.path.join(self.cache, name)
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8") as f:
            return f.read()

    def push(self, name: str, text: str) -> bool:
        """Commit our new vault on top of what we fetched. False = someone pushed in between."""
        with open(os.path.join(self.cache, name), "w", encoding="utf-8") as f:
            f.write(text)
        self._git("add", "--", name)
        self._git("commit", "-q", "-m", "sync", ok_codes=(0, 1))          # 1 = nothing to commit
        rc, out = self.run(["push", "-q", "origin", f"HEAD:refs/heads/{self.branch}"], self.cache, self.interactive)
        if rc == 0:
            return True
        low = out.lower()
        if "rejected" in low or "fetch first" in low or "non-fast-forward" in low:
            return False
        raise SyncError(classify(out), "\n".join(out.strip().splitlines()[-3:]))
