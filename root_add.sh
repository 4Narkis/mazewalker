#!/usr/bin/env bash
# root_add.sh – the ONLY part of MazeWalker that writes as root. Called by MazeWalker via sudo:
#   sudo bash root_add.sh <interface> <config-file> <sudoers-file>
# Does:      1. copies the (already checked) config to /etc/wireguard/<interface>.conf, mode 600, root only
#            2. checks the sudoers rule with visudo, then installs it (0440)
# Does NOT:  overwrite an existing config or rule (exit 3), delete anything, start the VPN.
# Exit:      0 ok · 2 wrong arguments · 3 already exists · 4 sudoers rule failed the check
set -euo pipefail

# ╔══════════════════════════════════════════════════════════════════╗
# ║  CHANGE HERE – nothing else in this file                         ║
# ╚══════════════════════════════════════════════════════════════════╝
WG_DIR="/etc/wireguard"            # where wg-quick looks for <interface>.conf
SUDOERS_DIR="/etc/sudoers.d"       # rule files; name starts with 30-mazewalker-wg-
# ════════════════════════════════════════════════════════════════════

iface="${1:-}"; conf="${2:-}"; rule="${3:-}"
[[ "$iface" =~ ^[A-Za-z0-9_.-]{1,15}$ ]] || { echo "bad interface name"; exit 2; }   # same rule as wgconf.py
[ -f "$conf" ] && [ -f "$rule" ] || { echo "missing file"; exit 2; }
target="$WG_DIR/$iface.conf"
rule_target="$SUDOERS_DIR/30-mazewalker-wg-${SUDO_USER:-$USER}-$iface"

if [ -e "$target" ]; then echo "exists: $target"; exit 3; fi
if [ -e "$rule_target" ]; then echo "exists: $rule_target"; exit 3; fi
visudo -cqf "$rule" || { echo "sudoers rule failed the check – nothing changed"; exit 4; }

[ -d "$WG_DIR" ] || install -d -m 0700 -o root -g root "$WG_DIR"   # existing folder: rights untouched
install -m 0600 -o root -g root "$conf" "$target"
install -m 0440 -o root -g root "$rule" "$rule_target"
echo "ok: $target + $rule_target"
