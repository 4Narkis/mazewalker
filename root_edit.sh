#!/usr/bin/env bash
# root_edit.sh – writes an edited WireGuard config. Called by MazeWalker via sudo:
#   sudo bash root_edit.sh <interface> <new-config-file>
# Does:      keeps the old config as <interface>.conf.bak-<date-time> (never deleted), installs the new one (600, root).
# Does NOT:  create new configs (only replaces an existing one), touch sudo rules, restart the VPN.
# Exit:      0 ok · 2 wrong arguments · 3 config doesn't exist
set -euo pipefail

# ╔══════════════════════════════════════════════════════════════════╗
# ║  CHANGE HERE – nothing else in this file                         ║
# ╚══════════════════════════════════════════════════════════════════╝
WG_DIR="/etc/wireguard"            # where wg-quick looks for <interface>.conf
# ════════════════════════════════════════════════════════════════════

iface="${1:-}"; conf="${2:-}"
[[ "$iface" =~ ^[A-Za-z0-9_.-]{1,15}$ ]] || { echo "bad interface name"; exit 2; }   # same rule as wgconf.py
[ -f "$conf" ] || { echo "missing file"; exit 2; }
target="$WG_DIR/$iface.conf"
[ -f "$target" ] || { echo "not found: $target"; exit 3; }
cp -p "$target" "$target.bak-$(date +%Y%m%d-%H%M%S)"
install -m 0600 -o root -g root "$conf" "$target"
echo "ok: $target (old one kept as .bak-…)"
