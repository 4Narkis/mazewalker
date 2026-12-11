#!/usr/bin/env bash
# tests/run.sh – all MazeWalker tests, one command. Uses the MazeWalker venv if installed (for the window test),
# else system python3 (window test is then skipped). Fakes only: no root, no network, no real VPN.
set -euo pipefail
cd "$(dirname "$0")"
PY=python3; [ -x ~/.local/share/mazewalker/venv/bin/python ] && PY=~/.local/share/mazewalker/venv/bin/python
[ -n "${MAZEWALKER_TEST_PY:-}" ] && PY="$MAZEWALKER_TEST_PY"
"$PY" -m unittest -v test_wgconf test_profiles test_vault test_diagnose test_history test_app
bash -n ../install.sh ../root_add.sh ../root_edit.sh && echo "shell syntax OK"
