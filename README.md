<p align="center"><img src="assets/icon.svg" alt="" width="120"></p>

# MazeWalker

**MazeWalker** is a terminal dashboard for your VPNs on Linux – WireGuard and Tailscale/Headscale in one window – that doesn't just show *connected / not connected*, but **walks the tunnel step by step and shows where it breaks**, with what to do about it.

Most VPN apps give you an on/off switch. When something doesn't work you're on your own: is it the key, the server, the network, DNS, the target? MazeWalker answers that.

<p align="center"><img src="assets/screenshot.png" alt="MazeWalker screenshot" width="100%"></p>

## What it does

- **All connections in one list** – any number of WireGuard VPNs plus your Tailscale (tailscale.com or your own Headscale). `Enter` = on/off.
- **Numbered steps for the selected connection.** The first ✗ is the problem, the cyan line says what to do:
  1. Does the server answer? (WireGuard handshake)
  2. Internet through the VPN (full tunnel) / which networks go through it (split tunnel)
  3. Your own targets behind the VPN – `Router=192.168.20.1` (ping) or `NAS=192.168.20.10:445` (connection)
- **It asks *why*.** Server never answers? MazeWalker checks your router, the internet **without** the VPN (is it even the VPN?) and the server name. Plus: data going out but nothing coming back, a dead DNS server inside the tunnel, and the café/hotel **address clash** (local Wi-Fi uses the VPN's range) – with the exact fix.
- **Deep test** (`t`, ~30 s): finds the biggest packet that gets through and suggests an MTU, and spots the stall pattern that usually means *the same config runs on another device*.
- **Drop history** (`h`): when a connection broke, for how long, at which step.
- **Safety switch-off.** A full tunnel whose server never answers kills your whole internet. If there's no answer within 20 s, MazeWalker switches it off again.
- **Add a VPN without the terminal** – pick the `.conf` file, MazeWalker shows full/split tunnel, the server, and **any commands the config would run as root** (`PostUp` & co.) – removed by default. Most VPN tools never tell you about those.
- **Edit without touching files** – full ↔ split tunnel, DNS, MTU, targets. The old config is kept as `.bak-<time>`.
- **Export / import** – your list, settings and targets in one file. Optionally with the configs (private keys) – then encrypted with your password (Argon2id + ChaCha20-Poly1305). Import only adds, never overwrites.
- **Sync between your devices** (`s`): type 24 words on a new device and your VPN list, targets and home settings appear. Encrypted on the device; any private Git repo stores it (your Gitea, GitHub …) – even an existing one like your dotfiles: MazeWalker only uses its own branch `mazewalker-sync`. Keys never sync – one config per device.
- **Desktop message** when a connection breaks by itself or works again (while MazeWalker is open; needs `notify-send`).
- English and German everywhere (follows your system language, or `MAZEWALKER_LANG=en|de`).

## Install

Tested in CI on Arch, Fedora, Debian, Ubuntu and openSUSE. Needs: Linux with systemd, Python 3.11+, `sudo`, `wireguard-tools` (for WireGuard; a `resolvconf` command for configs with DNS), `tailscale` (optional), `notify-send` / libnotify (optional, desktop messages), `git` (optional, sync).

Third-party: the sync word list is the BIP39 English list (`assets/bip39-english.txt`, MIT – see `assets/bip39-english.LICENSE`).

**Arch / Omarchy / Manjaro (AUR):**

```bash
yay -S mazewalker          # or paru -S mazewalker
mazewalker --setup         # once per user: on/off without a password for the VPNs in your list
```

Updates come with your normal system update. The package uses Arch's own `python-textual` and `python-cryptography`.

**Any other distro (Fedora, Debian, Ubuntu, openSUSE …):**

```bash
git clone https://github.com/4Narkis/mazewalker.git ~/mazewalker
cd ~/mazewalker && bash tests/run.sh && bash install.sh
mazewalker
```

`install.sh` puts Textual and cryptography into their own venv (`~/.local/share/mazewalker/venv` – your system Python stays untouched) and creates the command `~/.local/bin/mazewalker`. Update with `git pull`. Undo: see the top of `install.sh`.

## Keys

| Key | |
|---|---|
| `↑` `↓` | select a connection |
| `Enter` / `w` | on / off (on the `+` row: add) |
| `a` | add a WireGuard VPN from a `.conf` file |
| `e` | edit the selected connection |
| `x` | remove from the list (the config file stays) |
| `b` / `i` | export / import |
| `c` | check now |
| `t` | deep test (packet size, stalls) |
| `h` | drop history |
| `s` | sync (set up / sync now / show words) |
| `?` | help |

## Security – how it handles root

- MazeWalker itself runs as **your user**. Writing to `/etc/wireguard` happens only through two small scripts (`root_add.sh`, `root_edit.sh`) via `sudo`, with your password.
- Switching a VPN on/off without a password uses **one exact sudo rule per VPN** – `wg-quick up <name>`, `wg-quick down <name>`, `wg show <name> latest-handshakes`. **Never a wildcard**: since configs can run commands as root, `wg-quick up *` would hand root to anyone with your user account.
- Configs are stored root-only (`/etc/wireguard`, mode 600). Private keys are never shown or logged. The VPN list in `~/.config/mazewalker` contains no secrets.
- **One config per device.** The same WireGuard key on two devices makes both stall. MazeWalker warns about it when you export with keys.

## Status

`0.x` – young and moving. Tested automatically with fakes (`tests/run.sh`, also in CI) and by hand on Arch Linux. Bug reports with the output of the step view are very welcome.

**What's next:** see the [roadmap](ROADMAP.md) – OpenVPN, AUR package, more sync ways, SSH between your devices without an account, SSH, a window version.

## Related

[Wirewalker](https://github.com/4Narkis/wirewalker) – the sibling: see and scan what's on your wire.

## License

[AGPL-3.0](LICENSE). Free to use, study, change and share. If you run a changed version as a service for others, you must publish your changes too.

## Support

If MazeWalker saved you an evening of guessing: [buy me a coffee](https://buymeacoffee.com/laimless4e) ☕
