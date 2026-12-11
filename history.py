"""history.py – drop history per connection: when did it break, for how long, which step.

Does:      keep a small JSON file of problem periods ("events") per connection, opened when a check
           finds a ✗ and closed when the ✗ is gone. Writes only when something changes.
Does NOT:  run checks, hold secrets (only times, step number and the step's title).
Called by: mazewalker.py (after every check run, 'h' view) and tests/test_history.py.
Change here: file location, how many events are kept (box below).
"""
from __future__ import annotations

import json, os, time

# ╔══════════════════════════════════════════════════════════════════╗
# ║  CHANGE HERE – nothing else in this file                         ║
# ╚══════════════════════════════════════════════════════════════════╝
# Env MAZEWALKER_HISTORY wins (tests use it). Example: MAZEWALKER_HISTORY=/tmp/h.json
HISTORY_FILE = "~/.config/mazewalker/history.json"
MAX_EVENTS = 50          # per connection; oldest are dropped (a few KB in total)
# ════════════════════════════════════════════════════════════════════

INFO = ("MazeWalker drop history. 'events' = per connection (home or WireGuard short name) a list of "
        "problem periods: start/end as Unix time, end null = still broken, end \"?\" = MazeWalker was "
        "closed while broken. 'step'/'title' = the first failing step. Safe to delete.")


def _path(path: str | None) -> str:
    return os.path.expanduser(path or os.environ.get("MAZEWALKER_HISTORY") or HISTORY_FILE)


def load(path: str | None = None) -> dict[str, list[dict]]:
    try:
        with open(_path(path), encoding="utf-8") as f:
            ev = json.load(f).get("events", {})
        return ev if isinstance(ev, dict) else {}
    except (OSError, json.JSONDecodeError, AttributeError):
        return {}


def _save(events: dict, path: str | None) -> None:
    p = _path(path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = f"{p}.tmp-{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"_info": INFO, "events": events}, f, indent=1, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, p)


def record(results: dict[str, tuple[int, str] | None], now: float | None = None, path: str | None = None) -> bool:
    """results = {connection: (step, title) of the first ✗, or None = no problem}. True if the file changed.
    A problem that changes its step stays ONE event (the first step is what broke)."""
    now = time.time() if now is None else now
    ev = load(path); changed = False
    for key, problem in results.items():
        lst = ev.setdefault(key, [])
        is_open = bool(lst) and lst[-1].get("end") is None
        if problem and not is_open:
            lst.append({"start": int(now), "end": None, "step": problem[0], "title": problem[1]})
            del lst[:-MAX_EVENTS]; changed = True
        elif not problem and is_open:
            lst[-1]["end"] = int(now); changed = True
    if changed:
        _save({k: v for k, v in ev.items() if v}, path)
    return changed


def close_stale(path: str | None = None) -> None:
    """At start: events still open from the last run get end "?" (we don't know when they ended)."""
    ev = load(path); changed = False
    for lst in ev.values():
        if lst and lst[-1].get("end") is None:
            lst[-1]["end"] = "?"; changed = True
    if changed:
        _save(ev, path)


def duration(e: dict, now: float | None = None) -> int | None:
    """Seconds the problem lasted (until now if still open). None = unknown end."""
    end = e.get("end")
    if end == "?":
        return None
    return int((time.time() if now is None else now) if end is None else end) - int(e["start"])
