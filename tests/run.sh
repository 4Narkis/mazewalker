#!/usr/bin/env bash
# tests/run.sh – all MazeWalker tests, one command. Uses the MazeWalker venv if installed (for the window test),
# else system python3 (window test is then skipped). Fakes only: no root, no network, no real VPN.
set -euo pipefail
cd "$(dirname "$0")"
export MAZEWALKER_NOTIFY=0          # tests never pop up real desktop messages
export MAZEWALKER_SYNC="$(mktemp -d)/sync.json"   # tests never see (or sync) your real sync settings
export MAZEWALKER_SYNC_CACHE="$(dirname "$MAZEWALKER_SYNC")/sync-git"
PY=python3; [ -x ~/.local/share/mazewalker/venv/bin/python ] && PY=~/.local/share/mazewalker/venv/bin/python
[ -n "${MAZEWALKER_TEST_PY:-}" ] && PY="$MAZEWALKER_TEST_PY"
"$PY" -m unittest -v test_wgconf test_profiles test_vault test_diagnose test_history test_notify test_texts test_sync test_sync_git test_system test_cross test_packaging test_app
for f in ../install.sh ../root_add.sh ../root_edit.sh ../tools/release.sh ../tools/aur-publish.sh ../packaging/aur/PKGBUILD; do
  bash -n "$f" || { echo "shell syntax WRONG: $f"; exit 1; }      # one file per call – 'bash -n a b' only checks a
done; echo "shell syntax OK"
# launcher entry: written into a throw-away HOME, must name the command and open a terminal
t="$(mktemp -d)"; HOME="$t" XDG_DATA_HOME="" bash ../install.sh --desktop >/dev/null
grep -q '^Exec="'"$t"'/.local/bin/mazewalker"$' "$t/.local/share/applications/mazewalker.desktop" \
  && grep -q '^Terminal=true$' "$t/.local/share/applications/mazewalker.desktop" \
  || { echo "launcher entry WRONG"; exit 1; }
if command -v desktop-file-validate >/dev/null; then desktop-file-validate "$t/.local/share/applications/mazewalker.desktop"; fi
echo "launcher entry OK"
rm -rf "$t"
