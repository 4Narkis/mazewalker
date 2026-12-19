# AGENTS.md – MazeWalker

Rules for anyone (person or AI) changing this tool: a "change here" block at the top of each file, one job per file, texts in `texts.py` (EN + DE), one test per fix, docs + changelog with every change.

## Glossary
- **profile** = one WireGuard VPN in the list (`~/.config/mazewalker/profiles.json`), no secrets inside
- **interface / short name** = `/etc/wireguard/<name>.conf`, max 15 chars, `[A-Za-z0-9_.-]`
- **root commands / hooks** = `PreUp/PostUp/PreDown/PostDown` lines – wg-quick runs them as root
- **home VPN** = Tailscale (tailscale.com or your own Headscale)
- `L(en, de)` = pick text by language (`texts.py`)
- **sub-row** = a "why?" line under a step (row tuple with 5th field `True`): no number, never counts as the problem
- **way** = a place for the sync vault (`fetch`/`push`), e.g. `sync_git.GitWay`
- **tombstone** = `{"t", "deleted": true}` item: a removal that travels to the other devices
- **Probe** = `diagnose.Probe(run, ping, tcp, dns)` – the only way diagnose.py touches the system (tests hand in fakes)

## Files – one job each
| File | Job |
|---|---|
| `mazewalker.py` | the window (Textual): panels, keys, add/remove screens |
| `wgconf.py` | read a .conf: hooks, full/split, name check. Never prints the key |
| `profiles.py` | VPN list load/save/add/remove (+ `.bak`) |
| `texts.py` | screen texts EN + DE (new parts; old dashboard texts still inline) |
| `diagnose.py` | the "why?" checks (router, internet without VPN, server name, data, DNS, clash, MTU, stalls). Probe injected, no root |
| `notify.py` | desktop messages: what changed between two check runs (pure) + `notify-send` |
| `sync.py` | 24 words, keys, encrypted vault, merge per item, apply, `sync.json`, one round over any way |
| `sync_git.py` | the Git sync way (cache clone, fetch, push, error mapping) |
| `system.py` | facts about this Linux: real tool paths, package manager, install hints (no guessing of package names) |
| `packaging/aur/` | AUR `PKGBUILD` + `mazewalker.install`; `packaging/mazewalker.desktop` = system launcher. `pkgver` = `VERSION` (tested) |
| `tools/release.sh` · `tools/aur-publish.sh` | version tag (refuses without changelog/tests/push) · build + test + publish to the AUR (Arch) |
| `history.py` | drop history `~/.config/mazewalker/history.json` (open/close problem periods) |
| `vault.py` | export/import file: pack/unpack (Argon2id + ChaCha20-Poly1305), import plan |
| `root_edit.sh` | replace an existing config, old one kept as `.bak-<time>` |
| `root_add.sh` | the only root writer: config → /etc/wireguard (600) + exact sudo rule. Never overwrites |
| `install.sh` | venv, command, launcher entry, migration of the old single VPN, sudo rule per VPN |
| `tests/run.sh` | all tests, fakes only |

## Hard rules
- **Never a sudoers wildcard** (`wg-quick up *`): a config's root commands would make every user command root. One exact rule per VPN.
- Root commands in imported configs: always shown, removed by default (commented out, kept visible).
- Never delete user data: removing from the list keeps `/etc/wireguard/<name>.conf` and the rule; the original .conf is never touched.
- No secrets in git, logs, notifications or the profile list.
- Nothing assumed per user: check targets are empty unless the user types them.

## Decision log
- 11.12.2026 – Name MazeWalker (sibling of Wirewalker). Config/venv/command moved from vpn-top; old list copied once, old export format still accepted.
- 11.12.2026 – License AGPL-3.0: open source, changes to hosted versions must be published too. Dual licensing possible later → outside contributions only with a CLA.
- 11.12.2026 – No personal values in this repo. Personal settings come in via `install.sh --import <file>`.
- 11.12.2026 – Export: default without keys; keys only with a password + one-key-per-device warning. Import never overwrites. Crypto via pinned `cryptography` (stdlib has no Argon2id/AEAD) – same scheme a later sync will use.
- 11.12.2026 – Editing a config: read via `sudo cat`, change in Python (`wgconf.apply_edits`, tested), write via `root_edit.sh` (keeps `.bak-<time>`). Removed lines are commented out, not deleted.
- 11.12.2026 – Layout: connections list left, selected connection right as numbered steps (first ✗ = the problem). Home VPN is a row like the others.
- 11.12.2026 – Safety switch-off: full tunnel without server answer for 20 s is switched off again (WireGuard retries every 5 s, answers in ~1 RTT). Split tunnels are only marked.
- 11.12.2026 – Targets: no port = ping, port = TCP. Suggestions only from facts in the config (DNS servers), never guessed.
- 11.12.2026 – Terminal UI (Textual) first; a window app may follow.
- 11.12.2026 – Planned sync: all ways optional and swappable (off, file, any Git remote, WebDAV/S3, own relay, device-to-device).
- 11.12.2026 – Profile list as JSON with `_info`, not TOML. Short names `[A-Za-z0-9_.-]` (wg-quick allows `=+`, sudoers would need escaping).
- 11.12.2026 – 0.6 diagnosis: "why?" lines are sub-rows under the failed step, not new numbers – the first ✗ stays the place of the problem, the cause is named next to it.
- 11.12.2026 – Slow tests (MTU probe, stall pattern, ~30 s) only on request (t), never in the 30 s check loop. Results stay until the VPN goes off.
- 11.12.2026 – Address clash and other rows appear only when there is something to say (no "✓ no clash" clutter).
- 11.12.2026 – Profiles store the server address (`endpoints`, not secret) so the name check works without root. Old profiles: e → Save once.
- 11.12.2026 – Drop history as its own JSON file (with `_info`), written only on change, max 50 events per connection; safe to delete.
- 11.12.2026 – Launcher entry via `install.sh` (freedesktop .desktop, `Terminal=true`), not distro-specific – works with Walker and any other launcher.
- 11.12.2026 – 0.7: every screen text in both languages; `tests/test_texts.py` enforces it. Inline `L()` allowed for short labels, longer texts in `texts.py`.
- 11.12.2026 – Notifications only while MazeWalker is open (user picked the simple way; a background service may come later). Only changes the user didn't cause: not at start, not for switching on/off. Fallback = in-window message.
- 12.12.2026 – 0.8 sync: first round = word code + any Git remote (user pick). WebDAV, relay, device-to-device later as extra "ways".
- 12.12.2026 – 24 words (user pick: 256 bit, quantum margin). BIP39 English list; 4 letters per word are enough (dyslexia-friendly).
- 12.12.2026 – No keys/configs in sync (user pick): one config per device (same key on two devices = stalls, case 07.12.). Synced VPNs show "no config here".
- 12.12.2026 – Sync never deletes a VPN that has a config on this device – only marks it; the user decides with x.
- 12.12.2026 – Automatic sync never asks for anything (batch mode); a passphrase is only asked on manual s.
- 12.12.2026 – 0.8.1: sync uses its own orphan branch `mazewalker-sync` (user wants to use existing repos like his "arch"/dotfiles repo) – never commits to the user's branches.
- 12.12.2026 – Portability is a goal (user: "other people's setups differ, especially Fedora"): no distro-specific commands in texts – always via `system.py`; CI on 5 distros. NetworkManager backend = 0.9.
- 17.12.2026 – Home VPN: a registered device connects with bare `tailscale up` (its own saved settings win); login server + options only for the first registration. Field bug on the laptop.
- 19.12.2026 – 0.8.3 (user: "do the 4 improvements"): show this device's public key, route through another VPN, same server/network warnings, networks refused as targets. Public key is local only (not synced).
- 19.12.2026 – AUR package (user picked it over sync/NetworkManager): `yay -S mazewalker`, Arch's own python-textual/python-cryptography (no pip in the package), per-user part via `mazewalker --setup`. git clone + install.sh stays for other distros. Releases = tags `vX.Y.Z` via tools/release.sh only.
