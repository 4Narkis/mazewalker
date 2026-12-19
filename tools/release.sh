#!/usr/bin/env bash
# tools/release.sh – make a release: the version tag vX.Y.Z on GitHub (the AUR package builds from it).
# Run on the PC in the working copy, AFTER the version is pushed. Refuses when something is missing:
#   uncommitted changes · not on main · not pushed · no changelog entry · PKGBUILD version differs · tests fail · tag exists
# Next step afterwards (on Arch): bash tools/aur-publish.sh
set -euo pipefail
cd "$(dirname "$0")/.."

# ╔══════════════════════════════════════════════════════════════════╗
# ║  CHANGE HERE – nothing else in this file                         ║
# ╚══════════════════════════════════════════════════════════════════╝
BRANCH="main"                          # releases only from this branch
REMOTE="origin"                        # GitHub
# ════════════════════════════════════════════════════════════════════

no() { echo "✗ $*"; exit 1; }
ver="$(python3 -I -c 'import re,sys; print(re.search(r"^VERSION = \"([^\"]+)\"", open(sys.argv[1]).read(), re.M).group(1))' mazewalker.py)"
echo "== MazeWalker $ver"
[ -z "$(git status --porcelain)" ] || no "uncommitted changes – commit or stash first"
[ "$(git rev-parse --abbrev-ref HEAD)" = "$BRANCH" ] || no "not on $BRANCH"
git fetch -q "$REMOTE"
[ "$(git rev-parse HEAD)" = "$(git rev-parse "$REMOTE/$BRANCH")" ] || no "not pushed (or behind) – git push / git pull first"
grep -q "^## $ver " docs/AENDERUNGEN.md || no "no changelog entry '## $ver' in docs/AENDERUNGEN.md"
grep -q "^pkgver=$ver\$" packaging/aur/PKGBUILD || no "packaging/aur/PKGBUILD pkgver is not $ver"
if git rev-parse -q --verify "refs/tags/v$ver" >/dev/null || git ls-remote --exit-code --tags "$REMOTE" "v$ver" >/dev/null 2>&1; then
  no "tag v$ver exists already – bump VERSION for a new release"
fi
bash tests/run.sh >/tmp/mazewalker-release-tests.log 2>&1 || no "tests fail – see /tmp/mazewalker-release-tests.log"
echo "✓ checks passed"
git tag -a "v$ver" -m "MazeWalker $ver"
git push -q "$REMOTE" "v$ver"
echo "✓ tag v$ver is on GitHub. Next (on Arch): bash tools/aur-publish.sh"
