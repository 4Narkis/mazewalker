"""profiles.py – the list of WireGuard VPNs MazeWalker knows about.

Does:      load/save ~/.config/mazewalker/profiles.json, add/remove entries, read check targets.
Does NOT:  hold keys or configs (those stay root-only in /etc/wireguard/<interface>.conf),
           touch /etc, run anything.
Called by: mazewalker.py, install.sh (migration of the old single VPN), tests.
Change here: file location (box below).
"""
from __future__ import annotations

import json, os, shutil, time

# ╔══════════════════════════════════════════════════════════════════╗
# ║  CHANGE HERE – nothing else in this file                         ║
# ╚══════════════════════════════════════════════════════════════════╝
# Where the list lives. Env MAZEWALKER_PROFILES wins (tests use it).
# Example: MAZEWALKER_PROFILES=/tmp/test-profiles.json
PROFILES_FILE = "~/.config/mazewalker/profiles.json"
OLD_FILE = "~/.config/vpn-top/profiles.json"     # name before 0.5.0 – copied once (never moved or deleted)
# ════════════════════════════════════════════════════════════════════



def _path(path: str | None) -> str:
    """Explicit path > env MAZEWALKER_PROFILES > PROFILES_FILE (read at call time, so tests can switch it)."""
    return os.path.expanduser(path or os.environ.get("MAZEWALKER_PROFILES") or PROFILES_FILE)


INFO = ("MazeWalker VPN list. 'home' = the Tailscale/Headscale connection (login_server empty = tailscale.com, "
        "test_name = a name only your private DNS knows, up_flags = extra 'tailscale up' options). "
        "'profiles' = one entry per WireGuard VPN; its config is /etc/wireguard/<interface>.conf (root only). "
        "No secrets in here. 'checks' = \"Name=address\" (ping) or \"Name=address:port\" (connection). "
        "'changed' = last change (sync). 'config_here' false = came by sync, add this device's own .conf. "
        "Easier: change everything with 'e' in MazeWalker.")

HOME_DEFAULT = {"name": "Home VPN", "login_server": "", "up_flags": "--accept-routes", "test_name": "", "checks": []}


def _read(path: str) -> dict:
    """Whole file. Missing or broken → {} (a broken file is kept as .bak on the next save)."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def load(path: str | None = None) -> list[dict]:
    """All WireGuard profiles."""
    return [p for p in _read(_path(path)).get("profiles", []) if isinstance(p, dict) and p.get("interface")]


def load_home(path: str | None = None) -> dict:
    """Home VPN (Tailscale) settings, missing keys filled from HOME_DEFAULT."""
    h = _read(_path(path)).get("home")
    return {**HOME_DEFAULT, **(h if isinstance(h, dict) else {})}


def save(profiles: list[dict] | None = None, path: str | None = None, home: dict | None = None) -> None:
    """Write atomically; the previous version stays as profiles.json.bak. Parts not given are kept."""
    path = _path(path)
    old = _read(path)
    data = {"_info": INFO}
    if home is not None or "home" in old:              # written only once someone set it (install.sh migration checks for it)
        data["home"] = home if home is not None else old["home"]
    data["profiles"] = profiles if profiles is not None else old.get("profiles", [])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        os.replace(path, path + ".bak")
    tmp = f"{path}.tmp-{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def migrate_old(path: str | None = None) -> bool:
    """First start after the rename: copy the old vpn-top list if there is no MazeWalker list yet."""
    new, old = _path(path), os.path.expanduser(OLD_FILE)
    if path is None and os.environ.get("MAZEWALKER_PROFILES"):
        return False                                  # tests / custom location: leave alone
    if os.path.exists(new) or not os.path.exists(old):
        return False
    os.makedirs(os.path.dirname(new), exist_ok=True)
    shutil.copy2(old, new)
    return True


def has_home(path: str | None = None) -> bool:
    """True once home settings were set (by install.sh, import or 'e')."""
    return "home" in _read(_path(path))


def save_home(home: dict, path: str | None = None) -> None:
    """'changed' = when (sync: the newest change wins)."""
    save(None, path, {**home, "changed": time.time()})


def update(interface: str, changes: dict, path: str | None = None) -> None:
    """Change fields of one WireGuard profile. Sets 'changed' (sync) and clears 'removed on another device'
    (changing it again = you want to keep it)."""
    ps = load(path)
    for p in ps:
        if p["interface"] == interface:
            p.update(changes); p["changed"] = time.time(); p.pop("removed_elsewhere", None)
    save(ps, path)


def add(profile: dict, path: str | None = None) -> str:
    """'' = added, else short code (PROFILE_EXISTS).
    An entry that came by sync without a config here (config_here False) is completed, not refused."""
    path = _path(path)
    ps = load(path)
    old = next((p for p in ps if p["interface"] == profile["interface"]), None)
    if old is not None and old.get("config_here", True):
        return "PROFILE_EXISTS"
    profile.setdefault("added", time.strftime("%Y-%m-%d"))
    profile.setdefault("config_here", True)            # import without its config passes False
    profile["changed"] = time.time()
    if old is not None:
        old.update(profile); old.pop("removed_elsewhere", None)
        save(ps, path)
    else:
        save(ps + [profile], path)
    return ""


def needs_config(p: dict) -> bool:
    """Came by sync, no config on this device yet. Old entries (no field) were added here → have one."""
    return p.get("config_here", True) is False


def remove(interface: str, path: str | None = None) -> bool:
    """Take a VPN off the list (config in /etc/wireguard stays). True if it was there."""
    path = _path(path)
    ps = load(path)
    keep = [p for p in ps if p["interface"] != interface]
    if len(keep) == len(ps):
        return False
    save(keep, path)
    return True


def parse_checks(text: str) -> tuple[list[str], list[str]]:
    """'Router=192.168.6.1, NAS=10.0.0.5:445' → (['Router=192.168.6.1', 'NAS=10.0.0.5:445'], []).
    Without a port the target is pinged, with a port a connection is tried.
    Second list = entries that can't be used (shown to the user, never silently dropped)."""
    good, bad = [], []
    for part in (x.strip() for x in text.split(",")):
        if not part:
            continue
        name, eq, target = (x.strip() for x in part.partition("="))
        host, sep, port = target.rpartition(":")
        if not sep:
            host, port = target, ""
        ok = (eq and name and host and " " not in host and "=" not in host and not target_is_network(target)
              and (port == "" or (port.isdigit() and 0 < int(port) < 65536)))
        (good if ok else bad).append(f"{name}={target}" if ok else part)
    return good, bad


def target_is_network(target: str) -> bool:
    """'192.168.9.0/24', '192.168.9.0', '0.0.0.0' → True: a whole network, not a device – it never answers
    (field 18.12.2026: targets 'Router=192.168.9.0/24', 'All=0.0.0.0/24'). A .0 address is the network's own
    name in every home/office network (/24); in rare bigger networks it could be a device – then use another one."""
    host = target.rsplit(":", 1)[0] if target.count(":") == 1 else target
    if "/" in host:
        return True
    parts = host.split(".")
    return len(parts) == 4 and all(p.isdigit() for p in parts) and parts[3] == "0"
