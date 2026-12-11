"""notify.py – desktop messages when a connection breaks or works again (while MazeWalker is open).

Does:      compare the first problem per connection between two check runs (pure), and send a
           desktop message via notify-send (freedesktop notifications: mako, dunst, GNOME, KDE …).
Does NOT:  run in the background when MazeWalker is closed, show secrets, decide what a problem is
           (that's diagnose.first_problem).
Called by: mazewalker.py (_set_steps) and tests/test_notify.py.
Change here: on/off, also "works again", the command (box below).
"""
from __future__ import annotations

import os, shutil, subprocess

# ╔══════════════════════════════════════════════════════════════════╗
# ║  CHANGE HERE – nothing else in this file  (env variable wins)    ║
# ╚══════════════════════════════════════════════════════════════════╝
# Desktop messages on/off. Env MAZEWALKER_NOTIFY=0 switches them off (the in-window message stays).
ENABLED = os.environ.get("MAZEWALKER_NOTIFY", "1") != "0"
NOTIFY_BACK = True           # also say when a connection works again ("Company works again – was broken for 3 min")
NOTIFY_CMD = "notify-send"   # freedesktop tool (package libnotify). Missing → only the in-window message.
ICON = os.path.join(os.path.dirname(os.path.realpath(__file__)), "assets", "icon.svg")
TIMEOUT_MS = 10000           # how long the message stays (some notification daemons ignore this)
# ════════════════════════════════════════════════════════════════════


def changes(before: dict, now: dict) -> tuple[list[str], list[str]]:
    """before/now = {connection: (step, title, cause) = problem · None = works · "off" = switched off}.
    → (broke, back). Only works → problem and problem → works count. Not reported: a connection not in
    'before' (first check after start, just added) and anything to or from "off" – you switched it,
    you already know. You only hear about changes you didn't cause."""
    broke, back = [], []
    for key, p in now.items():
        if key not in before:
            continue
        if isinstance(p, tuple) and before[key] is None:
            broke.append(key)
        elif p is None and isinstance(before[key], tuple):
            back.append(key)
    return broke, back


def desktop(title: str, body: str, urgent: bool = False) -> bool:
    """Send one desktop message. False = not sent (switched off or notify-send missing) – never an error."""
    if not ENABLED or not shutil.which(NOTIFY_CMD):
        return False
    args = [NOTIFY_CMD, "-a", "MazeWalker", "-t", str(TIMEOUT_MS), "-u", "critical" if urgent else "normal"]
    if os.path.exists(ICON):
        args += ["-i", ICON]
    try:
        return subprocess.run(args + ["--", title, body], timeout=5, capture_output=True).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False
