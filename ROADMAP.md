# Roadmap

What's planned, in order. No dates – each step ships when it works and is tested.

## Rules that don't change
- **No account, ever.** Everything works locally. Sync is optional, and every sync way can be swapped or switched off.
- **Root stays small:** one exact sudo rule per VPN, never a wildcard. Commands inside configs are shown before anything runs.
- **One key per device.** MazeWalker helps you keep it that way, never works around it.

## ✅ 0.5 – done
List of all connections · numbered steps (first ✗ = the problem) · safety switch-off for dead full tunnels · add / edit VPNs without the terminal · root-command warning · encrypted export / import

## ✅ 0.6 – Deeper diagnosis – done
When a step fails, MazeWalker checks *why*:
- Internet without the VPN – is it even the VPN?
- Server name resolves? Data flows both ways?
- DNS inside the tunnel answers?
- MTU probe – finds the size that gets through, suggests it
- Address clash: your local network uses the same range as the VPN (café / hotel Wi-Fi)
- Stall pattern that means "same key on another device"
- Drop history: when did it break, for how long, which step

## 0.7 – Polish
- ✅ All texts in English and German (0.7.0)
- ✅ Notification when a VPN drops or works again – while MazeWalker is open (0.7.0)
- OpenVPN import
- ✅ Arch (AUR) package – `yay -S mazewalker` (0.8.4)

## 0.8 – Sync between your devices
Type a word code on the new device – your list, settings and targets appear. Encrypted on the device; storage only ever sees scrambled data. Pick any way, or several:
- ✅ 24-word code + encrypted vault (0.8.0)
- file (USB stick) – already works as export/import
- ✅ any Git remote (Gitea, GitHub, …) (0.8.0) – own branch, works in existing repos (0.8.1)
- WebDAV / Nextcloud / S3
- your own small relay container
- device to device, no storage at all

## Next – NetworkManager (Fedora / Ubuntu desktops)
Most desktop distros keep WireGuard (and OpenVPN) in NetworkManager, not in wg-quick. MazeWalker should show those
connections too, switch them with `nmcli` and run the same diagnosis on them – the biggest step for non-Arch users.

## 0.9 – SSH
Host list with "needs VPN X" (one click: VPN on → SSH opens) · SSH diagnosis (reachable → port → host key → login) · shows whether the server supports post-quantum key exchange · FIDO2 hardware keys

## 1.0 – Window app
Same features in a desktop window, for people who don't live in the terminal.

## Maybe later
- A hosted relay for people without a server – optional, never required; self-hosting stays free.

Ideas or a VPN problem MazeWalker can't explain yet? Open an issue.
