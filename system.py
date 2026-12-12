"""system.py – facts about THIS Linux: where tools are, how to install a package here.

Does:      find a tool's real path (also in sbin folders, which normal users often lack in PATH),
           name the package manager (pacman, dnf, rpm-ostree, apt, zypper) and build the matching
           install hint. Also a tiny command line for install.sh: `python3 system.py path wg-quick`.
Does NOT:  install anything, need root, guess package names it doesn't know (then it says so).
Called by: mazewalker.py (sudo rules, hints, DNS check), install.sh, tests/test_system.py.
Change here: the tables below (one line per distro / package).
"""
from __future__ import annotations

import os, shutil, sys

# ╔══════════════════════════════════════════════════════════════════╗
# ║  CHANGE HERE – nothing else in this file                         ║
# ╚══════════════════════════════════════════════════════════════════╝
# Extra folders searched after PATH. sudo's secure_path has them; a normal user's PATH often not (Debian).
SBIN_DIRS = ("/usr/local/sbin", "/usr/local/bin", "/usr/sbin", "/usr/bin", "/sbin", "/bin")
# Package manager → install command. Checked in this order. rpm-ostree first: on Fedora Atomic
# (Silverblue, Kinoite, Bazzite) dnf can't install into the system; /run/ostree-booted marks those.
MANAGERS = (
    ("rpm-ostree", "sudo rpm-ostree install {pkg}   (then reboot)"),
    ("pacman", "sudo pacman -S {pkg}"),
    ("dnf", "sudo dnf install {pkg}"),
    ("apt", "sudo apt install {pkg}"),
    ("zypper", "sudo zypper install {pkg}"),
)
# Tool → package name per manager ("*" = same everywhere). Only names we are sure of – unknown = generic hint.
PACKAGES = {
    "wg-quick": {"*": "wireguard-tools"},
    "wg": {"*": "wireguard-tools"},
    "git": {"*": "git"},
    "notify-send": {"pacman": "libnotify", "dnf": "libnotify", "rpm-ostree": "libnotify", "apt": "libnotify-bin"},
    # wg-quick needs a `resolvconf` command for DNS= lines. Arch: systemd-resolvconf (with systemd-resolved).
    "resolvconf": {"pacman": "systemd-resolvconf"},
}
# ════════════════════════════════════════════════════════════════════


def tool_path(name: str) -> str | None:
    """Absolute path of a tool, or None. PATH first, then the sbin folders."""
    found = shutil.which(name)
    if found:
        return found
    for d in SBIN_DIRS:
        p = os.path.join(d, name)
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return None


def rule_path(name: str) -> str:
    """Path for a sudo rule. sudo matches the real file, so a found path is right; not found → /usr/bin
    (most distros) – the rule then simply never matches, nothing is opened."""
    return tool_path(name) or f"/usr/bin/{name}"


def manager(root: str = "/") -> str:
    """'rpm-ostree' / 'pacman' / 'dnf' / 'apt' / 'zypper' / '' (unknown)."""
    if os.path.exists(os.path.join(root, "run/ostree-booted")) and tool_path("rpm-ostree"):
        return "rpm-ostree"
    for name, _ in MANAGERS[1:]:
        if tool_path(name):
            return name
    return ""


def install_hint(tool: str, mgr: str | None = None) -> str:
    """'sudo pacman -S wireguard-tools' – or '' if we don't know the package here (caller shows a generic text)."""
    mgr = manager() if mgr is None else mgr
    names = PACKAGES.get(tool, {})
    pkg = names.get(mgr) or names.get("*")
    cmd = dict(MANAGERS).get(mgr)
    return cmd.format(pkg=pkg) if pkg and cmd else ""


def has_resolvconf() -> bool:
    """wg-quick runs `resolvconf` for a config with DNS=. Missing → wg-quick up fails and removes the interface."""
    return tool_path("resolvconf") is not None


if __name__ == "__main__":          # for install.sh:  python3 system.py path wg-quick | hint wireguard
    what, tool = (sys.argv[1:3] + ["", ""])[:2]
    print(rule_path(tool) if what == "path" else install_hint(tool) if what == "hint" else "")
