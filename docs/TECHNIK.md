# MazeWalker – technical notes

## Flow: add a VPN
1. `PickConf` (DirectoryTree, *.conf only) → path.
2. `wgconf.inspect(text)` → ok / error code, hooks, full tunnel (AllowedIPs 0.0.0.0/0 or ::/0, unless `Table = off`), endpoints.
3. `AddVpn` screen → profile dict + config text (hooks commented out if the box is ticked).
4. `MazeWalker.root_add`: writes config + sudo rule to a private temp dir (0600, `$XDG_RUNTIME_DIR`), suspends the TUI, runs `sudo bash root_add.sh <iface> <conf> <rule>`, removes the temp dir.
5. `root_add.sh`: refuses existing config/rule (exit 3), `visudo -c` the rule (exit 4), then installs both. Nothing is written before all checks pass.
6. `profiles.add` → `~/.config/mazewalker/profiles.json` (previous version → `.bak`).

## App-launcher entry (0.6.1)
`install.sh` → `write_desktop`: `$DESKTOP_DIR/mazewalker.desktop` (freedesktop spec), `Terminal=true`, `Exec` = full path of `~/.local/bin/mazewalker` (launchers often lack `~/.local/bin` in PATH), icon = `assets/icon.svg` in the repo folder. `--desktop` writes only this. Tested in `tests/run.sh` with a throw-away HOME.

## Status without root
- on/off: `/sys/class/net/<iface>` exists
- speed: `/sys/class/net/<iface>/statistics/{rx,tx}_bytes`
- last server answer: `sudo -n wg show <iface> latest-handshakes` (allowed by the per-VPN rule)

## Sudo rule per VPN
`/etc/sudoers.d/30-mazewalker-wg-$USER-<iface>`: exactly `wg-quick up <iface>`, `wg-quick down <iface>`, `wg show <iface> latest-handshakes`. The pre-0.2.0 rule `30-mazewalker-wg-$USER` (company VPN) keeps working.

## How to change X (for developers)
| Value | File | Example |
|---|---|---|
| speed / check interval | `mazewalker.py` `LIVE_S`, `CHECK_S` | `CHECK_S = 60.0` |
| safety wait / knock interval | `mazewalker.py` `SAFETY_WAIT_S`, `KNOCK_EVERY_S` | `30`, `5` |
| internet test target | `mazewalker.py` `INTERNET_TEST` | `"9.9.9.9:443"` |
| when an answer counts as old | `mazewalker.py` `HANDSHAKE_STALE_S` | `300` |
| where the file picker starts | `mazewalker.py` `PICK_START` | `"/media/usb"` |
| home VPN server / checks | `mazewalker.py` block or env `VPN_LOGIN_SERVER`, `VPN_CHECKS` | `VPN_CHECKS="NAS=10.0.0.5:445"` |
| VPN list location | `profiles.py` `PROFILES_FILE` or env `MAZEWALKER_PROFILES` | `/tmp/p.json` |
| allowed short-name characters | `wgconf.py` `IFACE_PATTERN` **and** `root_add.sh` **and** `install.sh` (same regex 3×) | – |
| launcher entry folder | `install.sh` `DESKTOP_DIR` | `"$HOME/.local/share/applications"` |
| language | `texts.py` `LANGUAGE` or env `MAZEWALKER_LANG` | `de` |
| DNS test timeout | `diagnose.py` `DNS_TIMEOUT_S` | `3.0` |
| "out, nothing back" threshold | `diagnose.py` `DATA_MIN_TX_BYTES` | `8192` |
| lowest MTU tried / suggested | `diagnose.py` `MTU_PROBE_MIN` | `1200` |
| stall test length / thresholds | `diagnose.py` `STALL_PINGS`, `STALL_RTT_MS`, `STALL_FACTOR`, `LOSS_WARN_PCT` | `40`, `800`, `8`, `10` |
| sync every | `mazewalker.py` `SYNC_EVERY_S` | `600.0` |
| sync settings / Git cache | `sync.py` `SYNC_FILE` (env `MAZEWALKER_SYNC`), `sync_git.py` `CACHE_DIR` (env `MAZEWALKER_SYNC_CACHE`) | `"/tmp/s.json"` |
| what travels | `sync.py` `VPN_FIELDS`, `HOME_FIELDS` (whitelist) | add `"mtu"` |
| desktop messages on/off, "works again" | `notify.py` `ENABLED` (env `MAZEWALKER_NOTIFY=0`), `NOTIFY_BACK` | `False` |
| history file / events kept | `history.py` `HISTORY_FILE` or env `MAZEWALKER_HISTORY`, `MAX_EVENTS` | `100` |

## Tests
`bash tests/run.sh` – wgconf, profiles, vault, diagnose, history, headless window test (Textual `run_test`). Fakes only: no root, no network, no WireGuard.

## 0.3.0 – steps and safety
- `run_checks` → `self.steps[key]` per connection (`home` or interface); `render_detail` shows only `self.sel`.
- `wg_steps`: 1 handshake · 2 internet via `INTERNET_TEST` (full) or networks (split) · 3+ targets (`reach`: ping without port, TCP with port). Targets are skipped ("–") until step 1 is OK.
- `safety_watch` (thread, after switch-on): ping `knock_target` every `KNOCK_EVERY_S`, poll `wg show latest-handshakes`; full tunnel + no answer after `SAFETY_WAIT_S` → `sudo -n wg-quick down`, reason in `self.safety[iface]`.
- Profiles added from 0.3.0 also store `networks` (AllowedIPs) and `dns` (for suggestions). Older profiles work without them.

## 0.4.0 – edit + general home VPN
- `profiles.json` now: `{"_info", "home": {...}, "profiles": [...]}`. `home` is written only once set (install.sh migration checks for the key). `save()` keeps the part it isn't given.
- Edit WireGuard: `sudo cat` → `wgconf.settings` → `EditVpn` → `wgconf.check_edits` + `apply_edits` (AllowedIPs in the only [Peer], DNS/MTU in [Interface]; empty = line commented out) → `root_edit.sh`.
- Home steps: service · state · key expiry (`KEY_WARN_DAYS`) · shared networks (`shared_networks`: table 52 minus 100.64.0.0/10 and fd7a:115c:a1e0::/48) · private name (`test_name`) · targets.

## 0.5.0 – export/import file
- Plain: `{"format":"MazeWalker-export","version":1,"encrypted":false,"created","home","profiles"}` – never with `configs`.
- Encrypted: header `{format, version, encrypted, kdf{argon2id, memory_kib, iterations, lanes, salt}, cipher{chacha20-poly1305, nonce}}` + `data`. The header is the AEAD associated data, so weakening the KDF settings or swapping the nonce makes the file fail to open.
- Import: `vault.plan()` → add only new interfaces, home only if none set, configs only for added VPNs → `root_add_many` (one sudo session) with hooks stripped.
- `install.sh --import FILE` = same plan for plain files (e.g. a personal settings file kept in a private repo).

## 0.6.0 – deeper diagnosis
- `diagnose.py`: every check takes a `Probe(run, ping, tcp, dns)` → tests use fakes. Returns rows `(state, title, detail, fix[, sub])`.
- **Sub-rows** (5th field `True`) = "why?" lines under a step: rendered with `└`, no number, never "the problem". `first_problem(rows)` → (step, title, cause = first failed sub-row under it). Used by the detail view and the history.
- Why-rows when step 1 fails (never answered, or safety switch-off): `local_rows` (default gateway from `ip -j route show table main` → ping; internet via `INTERNET_TEST` TCP – skipped while a full tunnel is on, it would go into the tunnel) and `endpoint_rows` (`getent ahosts`; IP endpoints skipped; `endpoints` missing in pre-0.6 profiles → hint to save once with e).
- Step "data both ways": rx/tx from sysfs at this check vs the last (`wg_check_bytes`). Warn only if ≥ `DATA_MIN_TX_BYTES` out and 0 back (keepalive/rekey traffic is far below).
- DNS in tunnel: raw UDP query `. NS` (any resolver answers, REFUSED counts as an answer) – stdlib only, `DNS_TIMEOUT_S` per server.
- Address clash: local `scope link` routes (not VPN interfaces) vs VPN networks. Split: clash if a VPN route is as wide as or wider than the local one (a more specific route wins, so `/32` fixes it). Full tunnel: wg-quick sets `suppress_prefixlength 0`, so local routes always win → only targets inside the local range clash.
- Deep test `t` (thread): target = first check target, else config DNS, else knock target. MTU = binary search with `ping -M do -s size-28` between `MTU_PROBE_MIN` and the interface MTU (~8 probes). Stall = `STALL_PINGS` pings, pattern via `stall_pattern` (max ≥ `STALL_RTT_MS` and ≥ `STALL_FACTOR` × median). Rows kept in `self.deep[iface]` until the VPN goes off.
- `history.py`: `record({key: (step, title) | None})` after every check run, writes only on change; one event per problem period (step changes inside stay one event); `close_stale()` at start marks leftovers `end: "?"`. Home VPN key = `home`.
- Honest limits: IPv4 routes only for the clash check; the stall pattern is a hint (very weak Wi-Fi can look similar); a router that ignores ping is shown as `!`, not `✗`.

## 0.7.0 – texts + notifications
- No screen text is English-only. Short labels may stay inline as `L("…", "…")`; everything else is in `texts.py` (incl. `HELP`, `KEY` = footer labels, `COL` = device table headers; the column keys in `ALL_COLS` stay English, only the shown label is translated).
- `tests/test_texts.py` loads `texts.py` in English and German (child Python each) and fails if a text is identical in both (allowlist `SAME` for command names) or the `{placeholders}` differ.
- `notify.py`: `changes(before, now)` – values per connection: problem tuple / `None` (works) / `"off"`. Reported only None→problem (broke) and problem→None (back). New keys (first check, just added) and anything to/from "off" are silent. `desktop()` = `notify-send -a MazeWalker -u critical|normal -i assets/icon.svg -- title body`; False if off/missing → `tell_changes` falls back to the in-window message.
- `MazeWalker.tell_changes` runs in `_set_steps` after the history; `conn_on()` decides "off" (WireGuard: interface missing and not safety-switched; home: BackendState Stopped). `problem_since` gives the duration for "works again".
- `tests/run.sh` exports `MAZEWALKER_NOTIFY=0`, so tests never pop up real messages.

## 0.8.0 – sync
**Files.** `sync.py` = words, keys, vault, merge, apply, local settings, `sync_once(way, …)`. `sync_git.py` = `GitWay` (fetch/push). A new way (WebDAV, relay) = one new file with `fetch(name) → text|None` and `push(name, text) → bool` (False = someone pushed in between).

**Words.** BIP39 English list (`assets/bip39-english.txt`, MIT, see `.LICENSE`; SHA-256 pinned in `WORDLIST_SHA256`). 24 words = 256 bit entropy + 8 bit checksum (BIP39 standard, test vector in tests). Every word is unique by its first 4 letters → `find_word` matches on 4 letters; typos after that don't matter; checksum catches wrong/swapped words. No BIP39 seed derivation (PBKDF2) – we only use the word↔bytes encoding.

**Keys.** `HKDF-SHA256(entropy, salt "mazewalker-sync-v1", info "sync id" | "vault key")`. No Argon2: 256 random bits can't be brute-forced; Argon2 is for weak passwords (export file). File name `mazewalker-<id[:16]>.sync`.

**Vault.** JSON header `{format, version, id, cipher{name, nonce}}` + `data` = ChaCha20-Poly1305(key, random 96-bit nonce, plaintext `{"items": …}`, AAD = sorted header). Wrong words, changed header or changed data → `SYNC_BROKEN`. Post-quantum: 256-bit symmetric = ~128 bit against Grover.

**Items + merge.** `vpn:<interface>` / `home` → `{"t": changed, "data": {whitelisted fields}}` or `{"t", "deleted": true}`. Newest `t` wins, tie → local. `profiles.add/update/save_home` set `changed`. Clocks: relies on NTP (normal on Linux).
- `apply`: new VPN → `config_here: false`. Remote deletion newer than local change: entry without config → removed; with config → `removed_elsewhere: true` (not uploaded, so the deletion stays; any edit clears it and revives it everywhere). Interface names that fail `wgconf.iface_error` are ignored (they end up in sudo commands / `/etc` paths).
- Local deletions: `sync.remember_delete` → `sync.json` `deleted`, uploaded as tombstones, cleared after a successful round.

**Git way.** Private cache clone in `~/.local/share/mazewalker/sync-git` (rebuildable). `fetch` = `ls-remote` → `fetch` → `reset --hard FETCH_HEAD` (cache only). `push` = commit as `MazeWalker <sync@mazewalker.invalid>` → `push HEAD:refs/heads/<branch>`; rejected → `sync_once` fetches, merges, retries (3×, then `SYNC_BUSY`). Batch mode (`GIT_TERMINAL_PROMPT=0`, `ssh -o BatchMode=yes` unless you set `GIT_SSH_COMMAND`) for automatic syncs; on `SYNC_AUTH` the manual `s` runs again with the window suspended so git/ssh can ask for the passphrase. Error mapping in `classify()` (`AUTH_HINTS`, `NET_HINTS`, `NO_REPO_HINTS`).

**Window.** `sync_core` (lock, any thread) · `sync_bg` (start, every `SYNC_EVERY_S`, after add/edit/remove/import/home edit) · `sync_now` (s, passphrase fallback) · `after_sync` (reload, header `⇅ HH:MM` / `⇅ ! s`, message only for news unless manual). Setup saves `sync.json` only after a successful first round (no half-set-up sync). Leave = `sync.json` → `sync.json.left`.

**Local file.** `~/.config/mazewalker/sync.json`, mode 0600 from creation: way, remote, branch, entropy (hex), deleted, last_sync. The entropy is your 24 words – protect it like an SSH key. Tests export `MAZEWALKER_SYNC`/`MAZEWALKER_SYNC_CACHE` to temp paths so they never touch real sync.

**Tested:** words (BIP39 vectors, lenient typing, errors), vault (tamper, wrong words), merge/apply cases, two devices + push race with a fake way, real git against a local bare repo, and the full window flow (start → words → join on a 2nd device). Not tested: a real Gitea/GitHub over SSH, passphrase prompt.

## 0.8.1 – own sync branch, portability
- **Own branch.** `sync_git.DEFAULT_BRANCH = "mazewalker-sync"`. When the branch doesn't exist on the remote, `fetch` wipes the cache (only if `.git/mazewalker-cache` marks it as ours) and starts again → the first commit has no parent, so the branch shares no history with main (test: `merge-base` fails, main hash unchanged, user's clone `pull --ff-only` is a no-op). `fetch --depth 1`. Branch is a field in `SyncSetup`, stored in `sync.json`; 0.8.0 setups keep `"branch": "main"`.
- `classify` → `SYNC_PROTECTED` first (`PROTECTED_HINTS`: Gitea "protected branch", "pre-receive hook declined" …) – a retry can't fix those.
- **system.py**: `tool_path` (PATH, then `SBIN_DIRS` – Debian users lack sbin in PATH), `rule_path` (sudo matches the real file; not found → `/usr/bin/<tool>`, rule never matches = safe), `manager()` (`/run/ostree-booted` + rpm-ostree → `rpm-ostree`, else pacman/dnf/apt/zypper), `install_hint(tool)` from `PACKAGES` (only names we're sure of; else `""` → generic text). CLI `python3 system.py path|hint <tool>` for install.sh.
- **resolvconf check**: `resolvconf_rows(p)` – config has DNS and no `resolvconf` → ✗ row when off, and `action_wg` refuses to switch on (wg-quick would fail at `resolvconf -a` and delete the interface). Background: wg-quick only speaks resolvconf; Debian minimal has none, Ubuntu gets one from systemd-resolved, Arch needs systemd-resolvconf or openresolv.
- **CI**: job `distros` runs `tests/run.sh` in archlinux, fedora, debian, ubuntu, opensuse/tumbleweed containers (`fail-fast: false`) + prints what `system.py` sees.
- Known gap (→ 0.9): WireGuard connections managed by **NetworkManager** (Fedora/Ubuntu desktop default) are not shown or switched yet.

## 0.8.2 – home connect
- `home_up_args(home, BackendState)`: state in `TS_REGISTERED` (Stopped, Starting, Running, NeedsMachineAuth) → `[tailscale, up]` only; else login server + `up_flags` (first registration). Reason: `tailscale up` with any flags must repeat every non-default pref, else it refuses; bare `up` reuses the saved prefs (Tailscale docs). Field case 17.12.2026, laptop.
- `ts_outcome(rc, out)` → ok / register (`/register/` or "To authenticate, visit") / denied / flags / failed. Failures open a text view with `FAILED (rc)`, never "done".
- Not built: applying changed options to an already registered device (`tailscale set …`) – the edit screen says so.

## 0.8.3 – cross-VPN checks (field case 18.12.2026, laptop)
Case: laptop config DN-Geekbook "never answered" (client not active in UniFi); the phone's config DN-Handy (full tunnel) was on at the same time and carried the handshake; targets were networks. MazeWalker showed 4 generic causes. Now:
- `wgconf.public_key(private_b64)` (X25519 via cryptography, RFC 7748 vector in tests) – `inspect` stores only the public half (`ConfInfo.public_key`); profiles get `public_key` on add / edit / import. Not in `sync.VPN_FIELDS` (device-specific, never synced). Shown as an info sub-row in `why_server`.
- `diagnose.route_rows`: endpoint → IP (getent) → `ip -j route get` → `dev`; a dev that is another VPN (`other_vpns()`: list + `tailscale0`) → ✗ sub-row. Own interface / normal NIC → nothing.
- `diagnose.sibling_rows`: same endpoint (case-insensitive) → warn; both up and overlapping networks (not /0) → warn.
- `profiles.target_is_network`: `/` or IPv4 `….0` → refused by `parse_checks`; existing ones → `target_rows` ✗ "is a network". Trade-off: a real device at `….0` in a big network (/16) can't be a target – rare, documented.

## 0.8.4 – AUR package + releases
**Files.** `packaging/aur/PKGBUILD` (+ `mazewalker.install` = message after install), `packaging/mazewalker.desktop` (system launcher: `Exec=mazewalker`, `Icon=mazewalker`), `tools/release.sh`, `tools/aur-publish.sh`.

**Package layout.** `/usr/share/mazewalker/` (all `*.py`, `install.sh`, `root_add.sh`, `root_edit.sh`, `assets/` icon + word list), byte-compiled; `/usr/bin/mazewalker` = `exec python3 /usr/share/mazewalker/mazewalker.py`; launcher + hicolor icon; docs; licenses (AGPL + BIP39 MIT). Depends: python, python-textual, python-cryptography, sudo, iproute2, iputils. Optional: wireguard-tools, tailscale, git, libnotify, systemd-resolvconf. `check()` runs `tests/run.sh` against Arch's libraries (Arch extra had python-textual 8.2.8 on 19.12.2026 = our pinned version).

**Per-user part.** A package can't write per-user sudo rules. `mazewalker --setup` → `install.sh --system` (detected by the program living under `/usr/`): no venv, no `~/.local` command/launcher, warns if an old `~/.local/bin/mazewalker` would shadow the package; then migration, Tailscale operator, sudo rule per VPN, library check. New VPNs added with `a` get their rule from `root_add.sh` as before.

**How to release (developers).**
1. Bump `VERSION` (mazewalker.py) and `pkgver` (packaging/aur/PKGBUILD) – `tests/test_packaging.py` fails if they differ. Changelog entry `## X.Y.Z – …`.
2. Commit + push. 3. `bash tools/release.sh` (PC) → refuses on dirty tree / not pushed / no changelog / tests failing / tag exists; else tags `vX.Y.Z` and pushes the tag.
4. `bash tools/aur-publish.sh` (Arch) → copies PKGBUILD into `~/.cache/mazewalker-aur`, `updpkgsums`, `makepkg -f --syncdeps --cleanbuild` (build + tests), `.SRCINFO`, commit, push after "y". First time: AUR account + SSH key; the first push creates the package. Packaging-only fix of the same version: raise `pkgrel`.

**CI.** Job `aur-package` (archlinux container): `git archive` of the commit as the source tarball, `makepkg` as an unprivileged user (runs the tests), `namcap` (lint, not fatal), `pacman -U`, `mazewalker --version`.

**First CI run (19.12.2026):** job aur-package green (makepkg + check() with Arch's python-textual 8.2.8-2: 83 tests OK, pacman -U, `MazeWalker 0.8.4`). namcap: E missing `hicolor-icon-theme`, W `python-rich` only implicit → both added to depends. Remaining namcap warnings are expected: own modules side by side ("uninstalled dependency"), sudo/iproute2/iputils used as commands ("may not be needed"). The distro jobs failed on `test_package_function` (git refused the checkout: dubious ownership) → test now copies the tree without git.

**Tested here:** `package()` run for real into a temp folder (files, launcher, the installed copy prints its version), `install.sh --system` (no venv / command / launcher created). **Not tested here:** makepkg/pacman itself (no Arch in this workspace) – that's the CI job's first run, then the user's first publish.
