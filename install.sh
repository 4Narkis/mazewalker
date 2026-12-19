#!/usr/bin/env bash
# install.sh – installs/updates MazeWalker for THIS user. Run from the MazeWalker folder (git clone or unpacked release):
#   bash install.sh                      install / update
#   bash install.sh --import FILE        also import a NOT encrypted export file (VPN list + home settings, no keys)
#   bash install.sh --check              exit 0 if installed, pointing at this folder, all sudo rules in place
#   bash install.sh --desktop            only (re)write the app-launcher entry (Walker, GNOME, KDE …)
#   bash install.sh --system             per-user part only, for a system package (AUR): system Python, no venv,
#                                        no ~/.local command/launcher (the package has them). Same as: mazewalker --setup
# Python + Textual + cryptography go into ~/.local/share/mazewalker/venv (system Python untouched); command: ~/.local/bin/mazewalker.
# The program files stay in this folder (linked), so 'git pull' updates them.
# Asks your password for: tailscale operator (once), one exact sudo rule per WireGuard VPN in your list.
# Undo: rm -r ~/.local/share/mazewalker ~/.local/bin/mazewalker ~/.local/share/applications/mazewalker.desktop   (your list: ~/.config/mazewalker, rules: /etc/sudoers.d/30-mazewalker-wg-$USER*)
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"

# ╔══════════════════════════════════════════════════════════════════╗
# ║  CHANGE HERE – nothing else in this file                         ║
# ╚══════════════════════════════════════════════════════════════════╝
TEXTUAL_VERSION="8.2.8"                  # tested version (window toolkit)
CRYPTOGRAPHY_VERSION="46.0.7"            # tested version (export encryption: Argon2id + ChaCha20-Poly1305)
VENV="$HOME/.local/share/mazewalker/venv"
# App-launcher entry (freedesktop standard – read by Walker, GNOME, KDE, rofi …). Example: "$HOME/.local/share/applications"
DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
# ════════════════════════════════════════════════════════════════════

PY="$VENV/bin/python"
system=0; [ "${1:-}" = "--system" ] && { system=1; PY="$(command -v python3)"; shift; }   # package install: its Python + libraries
PROFILES="${MAZEWALKER_PROFILES:-$HOME/.config/mazewalker/profiles.json}"
wg_allowed() { local o; o=$(sudo -k -n wg show "$1" latest-handshakes 2>&1) && return 0; grep -qE "Unable to access interface|No such device" <<<"$o"; }
list_ifaces() { [ -f "$PROFILES" ] && python3 -I -c "import json,sys; [print(p['interface']) for p in json.load(open(sys.argv[1])).get('profiles',[])]" "$PROFILES" || true; }

write_desktop() {
  # Terminal=true: the launcher opens your terminal (Walker/Omarchy: its configured one). Exec = full path,
  # because launchers often don't have ~/.local/bin in their PATH.
  mkdir -p "$DESKTOP_DIR"
  cat > "$DESKTOP_DIR/mazewalker.desktop" <<D
[Desktop Entry]
Type=Application
Name=MazeWalker
GenericName=VPN dashboard
Comment=VPN status and diagnosis – shows where the tunnel breaks
Exec="$HOME/.local/bin/mazewalker"
Icon=$here/assets/icon.svg
Terminal=true
Categories=Network;
Keywords=vpn;wireguard;tailscale;headscale;network;
D
  echo "== app-launcher entry $DESKTOP_DIR/mazewalker.desktop"
}

import_file=""
case "${1:-}" in
  --desktop) write_desktop; exit 0 ;;
  --check)
    [ -x "$PY" ] && grep -qF "$here/mazewalker.py" ~/.local/bin/mazewalker 2>/dev/null && "$PY" -c "import textual, cryptography" 2>/dev/null || exit 1
    if command -v wg-quick >/dev/null; then for i in $(list_ifaces); do wg_allowed "$i" || exit 1; done; fi
    exit 0 ;;
  --import) import_file="${2:?--import needs a file}"; [ -f "$import_file" ] || { echo "not found: $import_file"; exit 1; } ;;
  "") ;;
  *) echo "unknown option: $1  (see the top of install.sh)"; exit 1 ;;
esac

if [ "$system" = 1 ]; then
  echo "== system package: Python + libraries come from the package manager"
  for old in ~/.local/bin/mazewalker ~/.local/share/applications/mazewalker.desktop; do
    [ -e "$old" ] && echo "   note: an older own install is still there and wins over the package: $old (remove it)"
  done
else
  echo "== Python environment + Textual $TEXTUAL_VERSION + cryptography $CRYPTOGRAPHY_VERSION"
  [ -x "$PY" ] || python3 -m venv "$VENV"
  "$VENV/bin/pip" install -q --upgrade "textual==$TEXTUAL_VERSION" "cryptography==$CRYPTOGRAPHY_VERSION"
fi
"$PY" -I -c "import sys; sys.path.insert(0, sys.argv[1]); import profiles; print('== copied your old vpn-top list') if profiles.migrate_old() else None" "$here"
if [ "$system" = 0 ]; then
  echo "== command ~/.local/bin/mazewalker"
  mkdir -p ~/.local/bin
  cat > ~/.local/bin/mazewalker <<W
#!/usr/bin/env bash
# MazeWalker – VPN dashboard + diagnosis (source: $here)
exec "$PY" "$here/mazewalker.py" "\$@"
W
  chmod 755 ~/.local/bin/mazewalker
  write_desktop
fi

if [ -n "$import_file" ]; then
  echo "== import $import_file (adds what's new, never overwrites)"
  "$PY" -I -c "import sys; sys.path.insert(0, sys.argv[1]); import profiles, vault
data = vault.unpack(open(sys.argv[2], encoding='utf-8').read())          # plain files only – encrypted: use 'i' in MazeWalker
pl = vault.plan(data, [p['interface'] for p in profiles.load()], profiles.has_home())
for p in pl['add']: profiles.add(dict(p))
if pl['home']: profiles.save_home({**profiles.HOME_DEFAULT, **pl['home']})
print('   added:', ', '.join(p.get('name') or p['interface'] for p in pl['add']) or 'nothing new',
      '· home settings', 'set' if pl['home'] else 'kept')" "$here" "$import_file"
fi

if command -v tailscale >/dev/null; then
  echo "== allow '$USER' to switch Tailscale without sudo (once, asks your password)"
  current="$(tailscale debug prefs 2>/dev/null | grep -o '"OperatorUser": *"[^"]*"' | cut -d'"' -f4 || true)"
  if [ "$current" = "$USER" ]; then echo "   already set"; else sudo tailscale set --operator="$USER" && echo "   done"; fi
fi

if command -v wg-quick >/dev/null || [ -x /usr/sbin/wg-quick ]; then
  WGQ="$("$PY" -I "$here/system.py" path wg-quick)"; WG="$("$PY" -I "$here/system.py" path wg)"   # real paths (sudo matches the file)
  for i in $(list_ifaces); do
    [[ "$i" =~ ^[A-Za-z0-9_.-]{1,15}$ ]] || { echo "== skipped '$i' – not a valid short name (edit $PROFILES)"; continue; }   # same rule as wgconf.py
    echo "== VPN '$i': switch on/off + see the status without a password (only these 3 commands)"
    if wg_allowed "$i"; then echo "   already set"; continue; fi
    rule="/etc/sudoers.d/30-mazewalker-wg-$USER-$i"
    tmp="$(mktemp)"
    printf '# MazeWalker: %s may switch the WireGuard VPN %s and read its status – nothing else\n%s ALL=(root) NOPASSWD: %s up %s, %s down %s, %s show %s latest-handshakes\n' \
      "$USER" "$i" "$USER" "$WGQ" "$i" "$WGQ" "$i" "$WG" "$i" > "$tmp"
    if sudo visudo -cqf "$tmp"; then sudo install -m 0440 -o root -g root "$tmp" "$rule" && echo "   done ($rule)"
    else echo "   sudo rule failed the syntax check – nothing changed"; fi
    rm -f "$tmp"
  done
else
  hint="$("$PY" -I "$here/system.py" hint wg-quick)"
  echo "== WireGuard tools not found – WireGuard part stays off (${hint:-install the package wireguard-tools})"
fi
echo "== check"
"$PY" -c "import textual, cryptography; print('Textual', textual.__version__, '· cryptography', cryptography.__version__, 'OK')"
echo "Done. Start: mazewalker  (or \"MazeWalker\" in your app launcher · a = add a VPN · ? = help)"
