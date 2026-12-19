#!/usr/bin/env python3
"""MazeWalker – VPN dashboard + diagnosis for Linux terminals.
Your HOME VPN (Tailscale, with tailscale.com or your own Headscale) plus ANY number of WireGuard VPNs, in one window.

Does:      show status/speed/checks, switch VPNs on/off, add a WireGuard VPN from a .conf file
           (no terminal), warn about root commands inside configs.
Does NOT:  store keys (they stay in /etc/wireguard, root only), write as root itself
           (that is root_add.sh, called via sudo once per new VPN).
Files:     wgconf.py (reads .conf) · profiles.py (the VPN list) · texts.py (screen texts) · root_add.sh
           diagnose.py (the "why?" checks) · history.py (drop history) · notify.py (desktop messages)
           sync.py (24 words, vault, merge) · sync_git.py (the Git way)
Panels (number key = show/hide):  1 checks   2 devices & traffic   3 log   4 VPN list
Keys: u connect home VPN · d disconnect · Enter/w selected VPN on/off · a add VPN · x remove from list
      t deep test (MTU, stalls) · h drop history · s sync · c re-run checks · n netcheck · p ping device · o no-sudo for home VPN · l log · m maximize · ? help · q quit
"""
from __future__ import annotations

import asyncio, ipaddress, json, os, re, shutil, socket, subprocess, sys, tempfile, threading, time
from collections import deque
from datetime import datetime
from pathlib import Path

from rich.text import Text
from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Checkbox, DataTable, DirectoryTree, Footer, Input, Label, Sparkline, Static, TextArea

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import diagnose, history, notify, profiles, sync, sync_git, system, vault, wgconf   # noqa: E402  (files next to this one)
from texts import T, L                                    # noqa: E402
import texts as TX                                        # noqa: E402

VERSION = "0.8.4"

# ╔══════════════════════════════════════════════════════════════════╗
# ║  CHANGE HERE – nothing else in this file  (env variable wins)    ║
# ╚══════════════════════════════════════════════════════════════════╝
TS = os.environ.get("TS_BIN", "tailscale")                                  # tailscale command
# Home VPN settings (login server, test name, targets) live in the VPN list file, changed with 'e'.
LIVE_S = 2.0            # seconds between speed updates
CHECK_S = 30.0          # seconds between check runs
HIST = 120              # graph points kept
KEY_WARN_DAYS = 14      # warn this long before the Tailscale login key expires
HANDSHAKE_STALE_S = 180 # WireGuard renews every ~2 min when traffic flows; older = "quiet or broken"
TCP_TIMEOUT_S = 2.0     # per check target with a port
PING_TIMEOUT_S = 2      # per check target without a port (ping)
# Safety switch-off: WireGuard knocks at the server every 5 s (protocol REKEY_TIMEOUT) and gets an
# answer in ~1 round trip when it works. No answer after 20 s = 4 knocks ignored → full tunnel goes off again.
SAFETY_WAIT_S = 20
SYNC_EVERY_S = 300.0   # automatic sync (quiet, never asks for a passphrase) – plus at start and after every change
KNOCK_EVERY_S = 5
INTERNET_TEST = "1.1.1.1:443"   # "Internet through the VPN?" for full tunnels (host:port, TCP)
PICK_START = os.path.expanduser("~/Downloads") if os.path.isdir(os.path.expanduser("~/Downloads")) else os.path.expanduser("~")
ROOT_HELPER = os.path.join(os.path.dirname(os.path.realpath(__file__)), "root_add.sh")
ROOT_EDIT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "root_edit.sh")
# ════════════════════════════════════════════════════════════════════

def wg_present() -> bool:
    """WireGuard tools installed (VPN list is only active then)."""
    return shutil.which("wg-quick") is not None

def wg_up(iface: str) -> bool:
    return os.path.isdir(f"/sys/class/net/{iface}")

def wg_bytes(iface: str) -> tuple[int, int]:
    """rx/tx byte counters of a WireGuard interface – readable without root (sysfs)."""
    try:
        r = int(open(f"/sys/class/net/{iface}/statistics/rx_bytes").read())
        t = int(open(f"/sys/class/net/{iface}/statistics/tx_bytes").read())
        return r, t
    except OSError:
        return 0, 0

def wg_handshake_age(iface: str) -> int | None:
    """Seconds since the server last answered. None = unknown (needs the sudo rule), -1 = never."""
    rc, out = run(["sudo", "-n", "wg", "show", iface, "latest-handshakes"], timeout=5)
    if rc != 0:
        return None
    try:
        ts = max(int(l.split()[1]) for l in out.splitlines() if l.strip())
    except (ValueError, IndexError):
        return -1
    return -1 if ts == 0 else int(time.time()) - ts

def shared_networks(table52: str) -> list[str]:
    """Routes Tailscale installed (table 52) minus its own device addresses = networks other devices share."""
    cgnat, ula = ipaddress.ip_network("100.64.0.0/10"), ipaddress.ip_network("fd7a:115c:a1e0::/48")
    out = []
    for line in table52.splitlines():
        parts = line.split()
        if not parts or parts[0] in ("throw", "unreachable", "local", "broadcast"):
            continue
        dest = parts[0]
        if dest == "default":
            out.append("default"); continue
        try:
            net = ipaddress.ip_network(dest, strict=False)
        except ValueError:
            continue
        if (net.version == 4 and net.subnet_of(cgnat)) or (net.version == 6 and net.subnet_of(ula)):
            continue
        out.append(str(net))
    return out

def ping(host: str) -> bool:
    rc, _ = run(["ping", "-c", "1", "-W", str(PING_TIMEOUT_S), host], timeout=PING_TIMEOUT_S + 2)
    return rc == 0

def reach(target: str) -> bool:
    """'host:port' → TCP connect · 'host' → ping."""
    host, sep, port = target.rpartition(":")
    return tcp(host, int(port)) if sep and port.isdigit() else ping(target)

def knock_target(p: dict) -> str:
    """Any address INSIDE the tunnel – a packet to it makes WireGuard knock at the server.
    It doesn't matter whether that address answers."""
    if p.get("full_tunnel"):
        return INTERNET_TEST.rsplit(":", 1)[0]
    for c in p.get("checks") or []:
        return c.split("=", 1)[1].rpartition(":")[0] or c.split("=", 1)[1]
    for n in p.get("networks") or []:
        try:
            net = ipaddress.ip_network(n, strict=False)
            return str(next(net.hosts(), net.network_address))
        except ValueError:
            continue
    return ""

def sudo_rule_text(user: str, iface: str) -> str:
    """Exactly 3 commands for exactly this VPN – never a wildcard (configs can run root commands)."""
    return (f"# MazeWalker: {user} may switch the WireGuard VPN '{iface}' and read its status – nothing else\n"
            f"{user} ALL=(root) NOPASSWD: {system.rule_path('wg-quick')} up {iface}, {system.rule_path('wg-quick')} down {iface}, "
            f"{system.rule_path('wg')} show {iface} latest-handshakes\n")

def run(args: list[str], timeout: int = 15) -> tuple[int, str]:
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except Exception as e:
        return 127, str(e)

def human(b: float, rate: bool = False) -> str:
    b = float(b or 0)
    for u in ("B", "KB", "MB", "GB", "TB"):
        if b < 1024:
            return (f"{b:.0f} {u}" if u == "B" else f"{b:.1f} {u}") + ("/s" if rate else "")
        b /= 1024
    return f"{b:.1f} PB"

def iso_ago(t: str | None) -> str:
    if not t or t.startswith("0001"):
        return TX.NEVER
    try:
        d = int(time.time() - datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp())
    except ValueError:
        return "?"
    if d < 0:
        return TX.IN.format(t=iso_in(-d))
    return TX.AGO.format(t=iso_in(d))

def iso_in(d: int) -> str:
    for n, u in ((86400, "d"), (3600, "h"), (60, "min")):
        if d >= n:
            return f"{d // n} {u}"
    return f"{d} s"

def tcp(host: str, port: int, timeout: float = TCP_TIMEOUT_S) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False

# ---------------------------------------------------------------- dialogs
class Confirm(ModalScreen[bool]):
    BINDINGS = [Binding("y", "yes", TX.KEY["yes"]), Binding("n,escape", "no", TX.KEY["no"])]
    def __init__(self, what: str, cmd: str = ""):
        super().__init__(); self.what, self.cmd = what, cmd
    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Label(self.what, id="what")
            if self.cmd:
                yield Static(Text("$ " + self.cmd, style="bold yellow"), id="cmd")
            with Horizontal(id="buttons"):
                yield Button(TX.YES_BTN, variant="success", id="yes")
                yield Button(TX.NO_BTN, variant="error", id="no")
    def action_yes(self): self.dismiss(True)
    def action_no(self): self.dismiss(False)
    @on(Button.Pressed)
    def pressed(self, e): self.dismiss(e.button.id == "yes")

class TextView(ModalScreen[None]):
    BINDINGS = [Binding("escape,q", "close", TX.KEY["close"])]
    def __init__(self, title: str, body):
        super().__init__(); self.t, self.body = title, body
    def compose(self) -> ComposeResult:
        with Vertical(id="viewer") as v:
            v.border_title = self.t
            with VerticalScroll():
                yield Static(self.body)
            yield Label(f"[dim]{TX.VIEW_HINT}[/]")
    def action_close(self): self.dismiss(None)

class ConfTree(DirectoryTree):
    """Folders + *.conf files only, no hidden files."""
    def filter_paths(self, paths):
        return [p for p in paths if not p.name.startswith(".") and (p.is_dir() or p.suffix.lower() == ".conf")]

class PickConf(ModalScreen[str | None]):
    """Step 1: pick a .conf file. Returns its path or None."""
    BINDINGS = [Binding("escape", "close", TX.KEY["cancel"]), Binding("backspace", "up", TX.KEY["up"])]
    def __init__(self, start: str = PICK_START):
        super().__init__(); self.start = start
    def compose(self) -> ComposeResult:
        with Vertical(id="viewer") as v:
            v.border_title = TX.ADD_TITLE
            yield Label(self.start, id="pick-path")
            yield ConfTree(self.start, id="tree")
            yield Label(f"[dim]{TX.ADD_HINT} · Backspace = {L('folder up', 'Ordner hoch')}[/]")
    def action_close(self): self.dismiss(None)
    def action_up(self):
        t = self.query_one(ConfTree); parent = str(Path(t.path).parent)
        t.path = parent; self.query_one("#pick-path", Label).update(parent)
    @on(DirectoryTree.FileSelected)
    def picked(self, e): self.dismiss(str(e.path))

class AddVpn(ModalScreen[dict | None]):
    """Step 2: show what the config does, ask names + checks. Returns the new profile + cleaned text, or None."""
    BINDINGS = [Binding("escape", "close", TX.KEY["cancel"])]
    def __init__(self, path: str, text: str, info: wgconf.ConfInfo, preset: dict | None = None):
        super().__init__(); self.path, self.text, self.info, self.preset = path, text, info, preset or {}
    def compose(self) -> ComposeResult:
        i = self.info
        with VerticalScroll(id="viewer") as v:
            v.border_title = TX.CHECK_TITLE
            yield Label(f"[dim]{self.path}[/]")
            yield Label((TX.FULL if i.full_tunnel else TX.SPLIT + ", ".join(i.allowed_ips))
                        + (f"\n{L('Server', 'Server')}: {', '.join(i.endpoints)}" if i.endpoints else ""))
            if i.hooks:
                yield Static(Text(TX.HOOKS_WARN + "\n" + "\n".join("   " + h for h in i.hooks), style="bold yellow"))
                yield Checkbox(TX.HOOKS_STRIP, True, id="strip")
            else:
                yield Label(f"[green]{TX.HOOKS_NONE}[/]")
            stem = Path(self.path).name
            pre = self.preset
            yield Label(TX.NAME_LABEL); yield Input(value=pre.get("name") or (stem[:-5] if stem.lower().endswith(".conf") else stem), id="name")
            yield Label(TX.IFACE_LABEL); yield Input(value=pre.get("interface") or wgconf.iface_from_filename(stem), id="iface", max_length=wgconf.IFACE_MAX_CHARS)
            yield from targets_block(wgconf.suggestions(i), ", ".join(pre.get("checks") or []))
            yield Label("", id="err")
            with Horizontal(id="buttons"):
                yield Button(TX.SAVE_BTN, variant="success", id="save")
                yield Button(TX.CANCEL_BTN, variant="error", id="cancel")
    def action_close(self): self.dismiss(None)
    @on(Button.Pressed, "#cancel")
    def cancel(self): self.dismiss(None)
    @on(Button.Pressed, "#suggest")
    def suggest(self): use_suggestions(self, wgconf.suggestions(self.info))
    @on(Button.Pressed, "#save")
    def save(self):
        iface = self.query_one("#iface", Input).value.strip()
        taken = any(p["interface"] == iface and not profiles.needs_config(p) for p in profiles.load())   # synced entry without config = fill it
        err = wgconf.iface_error(iface) or ("PROFILE_EXISTS" if taken else "")
        if err:
            self.query_one("#err", Label).update(f"[bold red]✗ {T[err]}[/]"); return
        good, bad = profiles.parse_checks(self.query_one("#checks", Input).value)
        if bad:
            self.query_one("#err", Label).update(f"[bold red]✗ {TX.BAD_TARGETS.format(bad=', '.join(bad))}[/]"); return
        strip = bool(self.info.hooks) and self.query_one("#strip", Checkbox).value
        self.dismiss({"profile": {"name": self.query_one("#name", Input).value.strip() or iface, "interface": iface,
                                  "type": "wireguard", "full_tunnel": self.info.full_tunnel,
                                  "networks": self.info.allowed_ips, "dns": self.info.dns, "endpoints": self.info.endpoints,
                                  "public_key": self.info.public_key,
                                  "checks": good},
                      "text": wgconf.strip_hooks(self.text) if strip else self.text})

def targets_block(sugg: list[str], value: str):
    """Shared by 'add' and 'edit': explanation, suggestions from the config, input field."""
    yield Label(TX.CHECKS_LABEL)
    if sugg:
        with Horizontal(id="sugg-row"):
            yield Label(TX.SUGGEST_LABEL + ", ".join(sugg) + "  ")
            yield Button(TX.SUGGEST_BTN, id="suggest", variant="primary")
    else:
        yield Label(f"[dim]{TX.NO_SUGGEST}[/]")
    yield Input(value=value, placeholder=TX.TARGETS_PLACEHOLDER, id="checks")

def use_suggestions(screen, sugg: list[str]):
    inp = screen.query_one("#checks", Input)
    have = [x.strip() for x in inp.value.split(",") if x.strip()]
    inp.value = ", ".join(have + [x for x in sugg if x not in have])

class EditVpn(ModalScreen[dict | None]):
    """Edit a WireGuard VPN: name, full/split, DNS, MTU, targets. cur = wgconf.settings() of its config."""
    BINDINGS = [Binding("escape", "close", TX.KEY["cancel"])]
    def __init__(self, p: dict, cur: dict):
        super().__init__(); self.p, self.cur = p, cur
        self.sugg = wgconf.suggestions(wgconf.ConfInfo(True, dns=p.get("dns") or []))
    def compose(self) -> ComposeResult:
        c, multi = self.cur, self.cur["peers"] > 1
        full = any(n in wgconf.FULL_TUNNEL_NETS for n in c["allowed"])
        with VerticalScroll(id="viewer") as v:
            v.border_title = TX.EDIT_VPN_TITLE.format(name=self.p.get("name") or self.p["interface"])
            yield Label(TX.NAME_LABEL); yield Input(value=self.p.get("name") or "", id="name")
            if multi:
                yield Label(f"[yellow]{TX.EDIT_MULTI}[/]")
            else:
                yield Checkbox(TX.EDIT_FULL, full, id="full")
                yield Label(TX.EDIT_NETS)
                yield Input(value="" if full else ", ".join(c["allowed"]), placeholder="192.168.6.0/24", id="nets")
            yield Label(TX.EDIT_DNS); yield Input(value=c["dns"], placeholder="192.168.6.1", id="dns")
            yield Label(TX.EDIT_MTU); yield Input(value=c["mtu"], placeholder="1420", id="mtu")
            yield from targets_block(self.sugg, ", ".join(self.p.get("checks") or []))
            yield Label("", id="err")
            with Horizontal(id="buttons"):
                yield Button(TX.SAVE, variant="success", id="save")
                yield Button(TX.CANCEL_BTN, variant="error", id="cancel")
    def action_close(self): self.dismiss(None)
    @on(Button.Pressed, "#cancel")
    def cancel(self): self.dismiss(None)
    @on(Button.Pressed, "#suggest")
    def suggest(self): use_suggestions(self, self.sugg)
    @on(Button.Pressed, "#save")
    def save(self):
        multi = self.cur["peers"] > 1
        full = False if multi else self.query_one("#full", Checkbox).value
        nets = ", ".join(self.cur["allowed"]) if multi else self.query_one("#nets", Input).value
        vals, errs = wgconf.check_edits(full or (multi and any(n in wgconf.FULL_TUNNEL_NETS for n in self.cur["allowed"])),
                                        nets, self.query_one("#dns", Input).value, self.query_one("#mtu", Input).value)
        good, bad = profiles.parse_checks(self.query_one("#checks", Input).value)
        msg = [T[e] for e in errs] + ([TX.BAD_TARGETS.format(bad=", ".join(bad))] if bad else [])
        if msg:
            self.query_one("#err", Label).update("[bold red]✗ " + "\n✗ ".join(msg) + "[/]"); return
        if multi:
            vals["allowed"] = self.cur["allowed"]
        self.dismiss({"name": self.query_one("#name", Input).value.strip() or self.p["interface"], "checks": good, **vals})

class EditHome(ModalScreen[dict | None]):
    """Edit the home VPN (Tailscale) settings. Returns the new settings dict or None."""
    BINDINGS = [Binding("escape", "close", TX.KEY["cancel"])]
    def __init__(self, h: dict):
        super().__init__(); self.h = h
    def compose(self) -> ComposeResult:
        h = self.h
        with VerticalScroll(id="viewer") as v:
            v.border_title = TX.HOME_TITLE
            yield Label(TX.HOME_NAME_L); yield Input(value=h["name"], id="name")
            yield Label(TX.HOME_SERVER_L); yield Input(value=h["login_server"], placeholder="https://hs.example.org", id="server")
            yield Label(TX.HOME_FLAGS_L); yield Input(value=h["up_flags"], id="flags")
            yield Label(TX.HOME_TEST_L); yield Input(value=h["test_name"], placeholder="nas.home.lan", id="test")
            yield from targets_block([], ", ".join(h["checks"]))
            yield Label("", id="err")
            with Horizontal(id="buttons"):
                yield Button(TX.SAVE, variant="success", id="save")
                yield Button(TX.CANCEL_BTN, variant="error", id="cancel")
    def action_close(self): self.dismiss(None)
    @on(Button.Pressed, "#cancel")
    def cancel(self): self.dismiss(None)
    @on(Button.Pressed, "#save")
    def save(self):
        good, bad = profiles.parse_checks(self.query_one("#checks", Input).value)
        server = self.query_one("#server", Input).value.strip()
        msg = ([TX.BAD_TARGETS.format(bad=", ".join(bad))] if bad else []) + \
              ([L("Login server must start with https://", "Anmeldeserver muss mit https:// beginnen")] if server and not server.startswith("https://") else [])
        if msg:
            self.query_one("#err", Label).update("[bold red]✗ " + "\n✗ ".join(msg) + "[/]"); return
        self.dismiss({"name": self.query_one("#name", Input).value.strip() or L("Home VPN", "Heim-VPN"), "login_server": server,
                      "up_flags": self.query_one("#flags", Input).value.strip(), "test_name": self.query_one("#test", Input).value.strip(),
                      "checks": good})

class ExportDlg(ModalScreen[dict | None]):
    """Ask what to export, password, file name. Returns {'configs': bool, 'password', 'path'} or None."""
    BINDINGS = [Binding("escape", "close", TX.KEY["cancel"])]
    def compose(self) -> ComposeResult:
        default = os.path.expanduser(f"~/mazewalker-export-{time.strftime('%Y-%m-%d')}{vault.FILE_SUFFIX}")
        with VerticalScroll(id="viewer") as v:
            v.border_title = TX.EXP_TITLE
            yield Checkbox(TX.EXP_CONFIGS, False, id="configs")
            yield Label(f"[yellow]{TX.EXP_KEY_WARN}[/]", id="keywarn")
            yield Label(TX.EXP_PW.format(n=vault.MIN_PASSWORD_CHARS)); yield Input(password=True, id="pw")
            yield Label(TX.EXP_PW2); yield Input(password=True, id="pw2")
            yield Label(TX.EXP_FILE); yield Input(value=default, id="path")
            yield Label("", id="err")
            with Horizontal(id="buttons"):
                yield Button(TX.EXP_BTN, variant="success", id="save")
                yield Button(TX.CANCEL_BTN, variant="error", id="cancel")
    def on_mount(self): self.query_one("#keywarn").display = False
    @on(Checkbox.Changed, "#configs")
    def toggled(self, e): self.query_one("#keywarn").display = e.value
    def action_close(self): self.dismiss(None)
    @on(Button.Pressed, "#cancel")
    def cancel(self): self.dismiss(None)
    @on(Button.Pressed, "#save")
    def save(self):
        cfg = self.query_one("#configs", Checkbox).value
        pw, pw2 = self.query_one("#pw", Input).value, self.query_one("#pw2", Input).value
        err = ("VAULT_PW_MISMATCH" if pw != pw2 else "VAULT_NEED_PASSWORD" if cfg and not pw
               else "VAULT_SHORT_PASSWORD" if pw and len(pw) < vault.MIN_PASSWORD_CHARS else "")
        if err:
            self.query_one("#err", Label).update(f"[bold red]✗ {T[err]}[/]"); return
        self.dismiss({"configs": cfg, "password": pw, "path": os.path.expanduser(self.query_one("#path", Input).value.strip())})

# Tailscale states of a device that is already registered (has its own saved settings).
TS_REGISTERED = ("Stopped", "Starting", "Running", "NeedsMachineAuth")

def home_up_args(home: dict, state: str | None) -> list[str]:
    """Registered device → bare 'tailscale up': Tailscale reconnects with the settings it saved itself
    (docs: "to reconnect, re-run tailscale up without any flags"). Passing options here would be refused
    as soon as they differ in any way (field 17.12.2026, laptop: --accept-dns=false set, MazeWalker sent only
    --accept-routes). New device → login server + options from the home settings, used for registering."""
    if state in TS_REGISTERED:
        return [TS, "up"]
    return [TS, "up", *(["--login-server", home["login_server"]] if home.get("login_server") else []), *home.get("up_flags", "").split()]

def ts_outcome(rc: int, out: str) -> str:
    """'ok' / 'register' (a login link to open) / 'denied' / 'flags' (other options already set) / 'failed'.
    A failure text may contain a link too (e.g. --login-server=https://…), so 'register' needs the real
    login phrase, not just 'http' + 'login'."""
    low = out.lower()
    if "/register/" in out or "to authenticate, visit" in low:
        return "register"
    if rc == 0:
        return "ok"
    if "access denied" in low or "permission denied" in low:
        return "denied"
    if "non-default flags" in low or "requires mentioning all" in low:
        return "flags"
    return "failed"

def how(tool: str, pkg: str) -> str:
    """Install hint for THIS system ('sudo dnf install git'), generic if the package manager is unknown."""
    return system.install_hint(tool) or TX.HOW_GENERIC.format(pkg=pkg)

def sync_error_text(e: "sync.SyncError") -> str:
    where = how("git", "git") if e.code == "SYNC_NO_GIT" else (e.where or "?")
    return TX.SYNC_ERR.get(e.code, e.code).format(where=where)

def resolvconf_rows(p: dict) -> list[tuple]:
    """wg-quick needs `resolvconf` for a config with DNS=; without it 'up' fails and removes the interface again.
    Differs per distro (Debian minimal: none · Arch: systemd-resolvconf · Fedora/Ubuntu: from systemd-resolved)."""
    if not p.get("dns") or system.has_resolvconf():
        return []
    return [("fail", TX.RESOLVCONF_MISSING, ", ".join(p["dns"]),
             TX.RESOLVCONF_FIX.format(how=system.install_hint("resolvconf") or TX.RESOLVCONF_GENERIC))]

class SyncSetup(ModalScreen[dict | None]):
    """First time s: start a new sync or join one. Returns {'mode': 'new'|'join', 'remote', 'entropy'?} or None."""
    BINDINGS = [Binding("escape", "close", TX.KEY["cancel"])]
    def compose(self) -> ComposeResult:
        with VerticalScroll(id="viewer") as v:
            v.border_title = TX.SYNC_TITLE
            yield Label(TX.SYNC_INTRO)
            yield Label(TX.SYNC_REMOTE_LABEL); yield Input(placeholder=TX.SYNC_REMOTE_EXAMPLE, id="remote")
            yield Label(TX.SYNC_BRANCH_LABEL); yield Input(value=sync_git.DEFAULT_BRANCH, id="branch")
            yield Label(TX.SYNC_WORDS_LABEL + "  " + L("(only for Join)", "(nur zum Beitreten)")); yield TextArea(id="words")
            yield Label("", id="err")
            with Horizontal(id="buttons"):
                yield Button(TX.SYNC_NEW, variant="success", id="new")
                yield Button(TX.SYNC_JOIN, variant="primary", id="join")
                yield Button(TX.CANCEL_BTN, variant="error", id="cancel")
    def action_close(self): self.dismiss(None)
    def err(self, msg: str): self.query_one("#err", Label).update(f"[bold red]✗ {msg}[/]")
    @on(Button.Pressed, "#cancel")
    def cancel(self): self.dismiss(None)
    @on(Button.Pressed, "#new, #join")
    def go(self, e):
        remote = self.query_one("#remote", Input).value.strip()
        branch = self.query_one("#branch", Input).value.strip() or sync_git.DEFAULT_BRANCH
        if not remote:
            self.err(TX.SYNC_NEED_REMOTE); return
        if e.button.id == "new":
            self.dismiss({"mode": "new", "remote": remote, "branch": branch}); return
        try:
            entropy = sync.from_words(self.query_one("#words", TextArea).text)
        except sync.SyncError as x:
            self.err(sync_error_text(x)); return
        self.dismiss({"mode": "join", "remote": remote, "branch": branch, "entropy": entropy})

class WordsView(ModalScreen[None]):
    """The 24 words, numbered, in columns. Closed only with the button (or Esc after reading)."""
    BINDINGS = [Binding("escape", "close", TX.KEY["close"])]
    def __init__(self, words: list[str]):
        super().__init__(); self.words = words
    def compose(self) -> ComposeResult:
        t = Text(); rows = (len(self.words) + 2) // 3
        for r in range(rows):
            for c in range(3):
                n = c * rows + r
                if n < len(self.words):
                    t.append(f"{n + 1:>3}. ", style="dim"); t.append(f"{self.words[n]:<12}", style="bold")
            t.append("\n")
        with Vertical(id="dialog") as v:
            v.border_title = TX.SYNC_WORDS_TITLE
            yield Static(t)
            yield Static(Text(TX.SYNC_WORDS_NOTE, style="yellow"))   # Static wraps long lines, Label cuts them
            with Horizontal(id="buttons"):
                yield Button(TX.SYNC_WORDS_DONE, variant="success", id="done")
    def action_close(self): self.dismiss(None)
    @on(Button.Pressed, "#done")
    def done(self): self.dismiss(None)

class SyncMenu(ModalScreen[str | None]):
    """s when sync is set up: sync now (default) · show words · leave."""
    BINDINGS = [Binding("escape", "close", TX.KEY["cancel"])]
    def __init__(self, info: str):
        super().__init__(); self.info = info
    def compose(self) -> ComposeResult:
        with Vertical(id="dialog") as v:
            v.border_title = TX.SYNC_TITLE
            yield Label(self.info)
            with Horizontal(id="buttons"):
                yield Button(TX.SYNC_MENU_NOW, variant="success", id="now")
                yield Button(TX.SYNC_MENU_WORDS, variant="primary", id="words")
                yield Button(TX.SYNC_MENU_LEAVE, variant="error", id="leave")
    def on_mount(self): self.query_one("#now", Button).focus()
    def action_close(self): self.dismiss(None)
    @on(Button.Pressed)
    def pressed(self, e): self.dismiss(e.button.id)

class VaultTree(DirectoryTree):
    """Folders + export files only."""
    def filter_paths(self, paths):
        return [p for p in paths if not p.name.startswith(".") and (p.is_dir() or p.suffix.lower() in (vault.FILE_SUFFIX, ".json"))]

class PickVault(PickConf):
    """Same as the .conf picker, but for export files."""
    def compose(self) -> ComposeResult:
        with Vertical(id="viewer") as v:
            v.border_title = TX.IMP_TITLE
            yield Label(self.start, id="pick-path")
            yield VaultTree(self.start, id="tree")
            yield Label(f"[dim]{TX.ADD_HINT} · Backspace = {L('folder up', 'Ordner hoch')}[/]")
    def action_up(self):
        t = self.query_one(VaultTree); parent = str(Path(t.path).parent)
        t.path = parent; self.query_one("#pick-path", Label).update(parent)

class AskPassword(ModalScreen[str | None]):
    BINDINGS = [Binding("escape", "close", TX.KEY["cancel"])]
    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Label(TX.IMP_PW); yield Input(password=True, id="pw")
            with Horizontal(id="buttons"):
                yield Button(TX.IMP_OPEN, variant="success", id="ok")
                yield Button(TX.CANCEL_BTN, variant="error", id="cancel")
    def action_close(self): self.dismiss(None)
    @on(Input.Submitted)
    def sub(self): self.dismiss(self.query_one("#pw", Input).value)
    @on(Button.Pressed)
    def pressed(self, e): self.dismiss(self.query_one("#pw", Input).value if e.button.id == "ok" else None)

class Panel(Container):
    ALLOW_MAXIMIZE = True

# ---------------------------------------------------------------- app
HOME = "home"   # row key of the home VPN in the connections list

class MazeWalker(App):
    TITLE = "MazeWalker"
    CSS = """
    #header { height: 1; background: $boost; padding: 0 1; }
    Panel { border: round $primary-darken-1; border-title-color: $accent; border-title-style: bold; padding: 0 1; }
    Panel:focus-within { border: round $accent; }
    #top { height: 1fr; }
    #left { width: 2fr; }
    #right { width: 3fr; }
    #vpns { height: 1fr; }
    #vpns DataTable { height: 1fr; }
    #traffic { height: auto; }
    #detail { height: 1fr; }
    #peers { height: 1fr; }
    #peers DataTable { height: 1fr; }
    #log { height: 9; }
    #viewer Input { margin-bottom: 1; }
    #err { height: auto; }
    #sugg-row { height: auto; }
    #sugg-row Label { padding-top: 1; }
    .graph-label { height: 1; }
    Sparkline { height: 2; }
    #spark-rx > .sparkline--max-color { color: $success; }
    #spark-tx > .sparkline--max-color { color: $warning; }
    Screen.narrow #top { layout: vertical; }
    Screen.narrow #left, Screen.narrow #right { width: 1fr; height: 1fr; }
    Screen.short #log { display: none; }
    Screen.short Sparkline { height: 1; }
    .hidden { display: none; }
    Confirm, TextView { align: center middle; }
    #dialog { width: 80%; max-width: 100; height: auto; padding: 1 2; border: thick $accent; background: $surface; }
    #dialog #what { margin-bottom: 1; width: 1fr; }
    #dialog #cmd { margin-bottom: 1; }
    #buttons { height: auto; align-horizontal: center; }
    #buttons Button { margin: 0 2; }
    #viewer { width: 90%; height: 90%; border: round $accent; background: $surface; padding: 0 1; }
    """
    BINDINGS = [
        Binding("w", "toggle_sel", TX.KEY["on"]),
        Binding("a", "add", TX.KEY["add"]), Binding("e", "edit", TX.KEY["edit"]), Binding("x", "remove", TX.KEY["remove"]),
        Binding("b", "export", TX.KEY["export"]), Binding("i", "import", TX.KEY["import"]),
        Binding("c", "checks", TX.KEY["check"]), Binding("t", "deep", TX.KEY["deep"]), Binding("h", "history", TX.KEY["drops"]), Binding("s", "sync", TX.KEY["sync"]),
        Binding("n", "netcheck", TX.KEY["netcheck"], show=False), Binding("p", "ping", TX.KEY["ping"], show=False),
        Binding("o", "operator", TX.KEY["operator"], show=False), Binding("l", "logs", TX.KEY["log"], show=False),
        Binding("m", "maximize", TX.KEY["max"]), Binding("question_mark", "help", TX.KEY["help"]), Binding("q", "quit", TX.KEY["quit"]),
    ]

    def __init__(self):
        super().__init__()
        self.st: dict = {}; self.prev: dict = {}; self.rates: dict = {}
        self.rx, self.tx = deque([0.0] * HIST, maxlen=HIST), deque([0.0] * HIST, maxlen=HIST)
        self.steps: dict[str, list[tuple]] = {}      # connection key → [(state ok/warn/fail/info, title, detail, fix)]
        self.checked_at = ""
        self.selected_ip: str | None = None
        self.cols: tuple = ()
        self.has_home = shutil.which(TS) is not None
        profiles.migrate_old()
        self.profiles: list[dict] = profiles.load()
        self.home: dict = profiles.load_home()
        self.sel: str | None = HOME if self.has_home else (self.profiles[0]["interface"] if self.profiles else None)
        self.wg_prev: dict = {}; self.wg_rate: dict = {}; self.wg_hs: dict = {}   # per interface
        self.safety: dict[str, str] = {}             # interface → why MazeWalker switched it off
        self.wg_check_bytes: dict[str, tuple] = {}   # interface → (rx, tx) at the last check (step "data both ways")
        self.deep: dict[str, list[tuple]] = {}       # interface → rows of the last deep test (t), until it goes off
        history.close_stale()
        self.problems: dict = {}                     # connection → first problem / None (ok) / "off" at the last check (notify.py)
        self.problem_since: dict[str, float] = {}    # connection → when its current problem was first seen
        self.sync_state: dict = sync.load_state()    # {} = sync not set up on this device
        self.sync_msg = ""                           # header: "⇅ 14:02" or "⇅ !" (last error kept for the menu)
        self.sync_err = ""
        self.sync_lock = threading.Lock()            # automatic and manual sync never run at the same time

    def compose(self) -> ComposeResult:
        yield Static(id="header")
        with Horizontal(id="top"):
            with Vertical(id="left"):
                with Panel(id="vpns") as p:
                    p.border_title = L("Connections", "Verbindungen")
                    yield DataTable(cursor_type="row", id="vpn-table")
                with Panel(id="traffic") as p:
                    p.border_title = L("Traffic (all)", "Verkehr (alle)")
                    yield Label(id="lbl-rx", classes="graph-label"); yield Sparkline([0], id="spark-rx")
                    yield Label(id="lbl-tx", classes="graph-label"); yield Sparkline([0], id="spark-tx")
            with Vertical(id="right"):
                with Panel(id="detail") as p:
                    p.border_title = "–"
                    yield VerticalScroll(Static(id="detail-body"))
                with Panel(id="peers") as p:
                    p.border_title = L("Home VPN devices", "Geräte im Heim-VPN")
                    yield DataTable(cursor_type="row", zebra_stripes=True, id="table")
        with Panel(id="log") as p:
            p.border_title = L("Home VPN log (tailscaled)", "Heim-VPN-Log (tailscaled)")
            yield Static(id="log-body")
        yield Footer()

    def on_mount(self):
        self.apply_size(self.size.width, self.size.height)
        self.query_one("#vpn-table", DataTable).add_columns(" ", L("name", "Name"), L("status", "Status"), L("tunnel", "Tunnel"), "↓/s")
        self.render_vpns(); self.show_sel()
        self.poll(); self.run_checks(); self.read_log()
        self.set_interval(LIVE_S, self.poll)
        self.set_interval(CHECK_S, self.run_checks)
        self.set_interval(10, self.read_log)
        self.set_interval(SYNC_EVERY_S, self.sync_bg)
        self.sync_bg()
        self.query_one("#vpn-table", DataTable).focus()

    def on_resize(self, e):
        self.apply_size(e.size.width, e.size.height)

    ALL_COLS = (" ", "device", "user", "vpn ip", "connection", "↓/s", "↑/s", "handshake")
    def apply_size(self, w: int, h: int):
        self.screen.set_class(w < 110, "narrow"); self.screen.set_class(h < 30, "short")
        ew = w if w < 110 else w * 3 // 5
        cols = list(self.ALL_COLS)
        if ew < 95: cols.remove("vpn ip")
        if ew < 82: cols.remove("handshake")
        if ew < 66: cols.remove("connection")
        if tuple(cols) != self.cols:
            self.cols = tuple(cols)
            t = self.query_one("#table", DataTable); t.clear(columns=True); t.add_columns(*[TX.COL.get(c, c) for c in cols])
            if self.st: self.render_peers()

    def sel_profile(self) -> dict | None:
        return next((p for p in self.profiles if p["interface"] == self.sel), None)

    def show_sel(self):
        """Right side shows only the selected connection; devices + log only for the home VPN."""
        home = self.sel == HOME
        self.query_one("#peers").set_class(not home, "hidden")
        self.query_one("#log").set_class(not home, "hidden")
        p = self.sel_profile()
        self.query_one("#detail").border_title = self.conn_name(self.sel) if self.sel else "–"
        self.render_detail()

    # ------------------------------------------------------------ data
    @work(thread=True, exclusive=True, group="poll")
    def poll(self):
        rc, out = run([TS, "status", "--json"], timeout=8) if self.has_home else (1, "")
        try:
            st = json.loads(out) if rc == 0 else {}
        except json.JSONDecodeError:
            st = {}
        if rc != 0:
            st = {"_error": out}
        self.call_from_thread(self._set, st)

    def _set(self, st: dict):
        now = time.time(); srx = stx = 0.0
        for p in (st.get("Peer") or {}).values():
            k = p.get("ID") or p.get("HostName"); rx, tx = p.get("RxBytes", 0), p.get("TxBytes", 0)
            if k in self.prev:
                t0, rx0, tx0 = self.prev[k]; dt = max(now - t0, 0.1)
                r = (max(rx - rx0, 0) / dt, max(tx - tx0, 0) / dt)
            else:
                r = (0.0, 0.0)
            self.prev[k] = (now, rx, tx); self.rates[k] = r; srx += r[0]; stx += r[1]
        self.home_rate = (srx, stx)
        for p in self.profiles:                      # WireGuard: speed from each interface's counters
            i = p["interface"]
            if wg_up(i):
                r, t = wg_bytes(i)
                if i in self.wg_prev:
                    t0, r0, x0 = self.wg_prev[i]; dt = max(now - t0, 0.1)
                    self.wg_rate[i] = (max(r - r0, 0) / dt, max(t - x0, 0) / dt)
                self.wg_prev[i] = (now, r, t)
            else:
                self.wg_prev.pop(i, None); self.wg_rate[i] = (0.0, 0.0)
        wrx = sum(r[0] for r in self.wg_rate.values()); wtx = sum(r[1] for r in self.wg_rate.values())
        self.rx.append(srx + wrx); self.tx.append(stx + wtx); self.st = st
        self.render_header(); self.render_peers(); self.render_graph(); self.render_vpns()

    @work(thread=True, exclusive=True, group="checks")
    def run_checks(self):
        steps = {}
        if self.has_home:
            steps[HOME] = self.home_steps()
        if wg_present():
            for p in self.profiles:
                steps[p["interface"]] = self.wg_steps(p)
        self.call_from_thread(self._set_steps, steps)

    def home_steps(self) -> list[tuple]:
        """Fixed order: service · logged in · key · shared networks · private names · your targets."""
        rows = []; add = lambda *r: rows.append(r); h = self.home
        rc, active = run(["systemctl", "is-active", "tailscaled"])
        if active.strip() == "active":
            add("ok", L("VPN service (tailscaled) running", "VPN-Dienst (tailscaled) läuft"), "", "")
        else:
            add("fail", L("VPN service (tailscaled) not running", "VPN-Dienst (tailscaled) läuft nicht"), TX.SERVICE_STATE.format(s=active.strip() or '?'), "sudo systemctl enable --now tailscaled")
            return rows
        rc, out = run([TS, "status", "--json"], timeout=8)
        try:
            st = json.loads(out) if rc == 0 else {}
        except json.JSONDecodeError:
            st = {}
        state = st.get("BackendState", "unknown")
        server = h["login_server"] or "tailscale.com"
        expl = {"Running": ("ok", L(f"Connected ({server})", f"Verbunden ({server})"), ""),
                "Stopped": ("info", L("Switched off", "Ausgeschaltet"), L("Enter = switch on", "Enter = einschalten")),
                "NeedsLogin": ("fail", L("Not logged in (or key expired)", "Nicht angemeldet (oder Schlüssel abgelaufen)"), TX.HOME_LOGIN_FIX),
                "NeedsMachineAuth": ("fail", L("Waiting for approval on the server", "Wartet auf Freigabe am Server"), TX.HOME_APPROVE_FIX),
                "Starting": ("info", L("Connecting …", "Verbinde …"), "")}.get(state, ("fail", TX.HOME_STATE.format(state=state), L("see the log below", "siehe Log unten")))
        add(expl[0], expl[1], "", expl[2])
        if state != "Running":
            return rows
        me = st.get("Self") or {}
        exp = me.get("KeyExpiry")
        if exp and not exp.startswith("0001"):
            left = datetime.fromisoformat(exp.replace("Z", "+00:00")).timestamp() - time.time()
            soon = left < KEY_WARN_DAYS * 86400
            add("warn" if soon else "ok", L(f"Login key expires in {iso_in(int(max(left, 0)))}", f"Anmeldeschlüssel läuft ab in {iso_in(int(max(left, 0)))}"), "",
                L("after expiry: switch on, then log in again", "nach Ablauf: einschalten, dann neu anmelden") if soon else "")
        for x in st.get("Health") or []:
            add("warn", "Tailscale: " + x, "", "")
        rc, routes = run(["ip", "route", "show", "table", "52"])
        nets = shared_networks(routes)
        if "default" in nets:
            add("info", L("Exit node in use: ALL internet goes through another device", "Exit-Node aktiv: GESAMTES Internet läuft über ein anderes Gerät"), "", "")
        nets = [n for n in nets if n != "default"]
        add("ok" if nets else "info", L("Shared networks: ", "Freigegebene Netze: ") + (", ".join(nets) if nets else L("none", "keine")), "",
            "" if nets else L("only needed if a device shares its network – then 'up options' need --accept-routes (e)",
                              "nur nötig, wenn ein Gerät sein Netz freigibt – dann braucht 'up-Optionen' --accept-routes (e)"))
        if h["test_name"]:
            rc, out = run(["getent", "hosts", h["test_name"]], timeout=5)
            add("ok" if rc == 0 else "fail", L("Private names work", "Private Namen gehen") + f"  ({h['test_name']} → {out.split()[0] if rc == 0 and out else L('not found', 'nicht gefunden')})",
                "", "" if rc == 0 else TX.HOME_DNS_FIX)
        for c in h["checks"]:
            cname, hp = c.split("=", 1); okk = reach(hp)
            add("ok" if okk else "fail", f"{cname}  {hp}  {L('reachable', 'erreichbar') if okk else L('NOT reachable', 'NICHT erreichbar')}", "",
                "" if okk else TX.HOME_ACL_FIX)
        if not h["checks"]:
            add("info", L("Your targets: none", "Deine Ziele: keine"), "", L("e = edit → targets (optional)", "e = bearbeiten → Ziele (optional)"))
        return rows

    def probe(self) -> diagnose.Probe:
        return diagnose.Probe(run=run, ping=ping, tcp=tcp)

    def skip_devs(self) -> list[str]:
        """Interfaces that are VPNs, not local networks (for router / clash checks)."""
        return [p["interface"] for p in self.profiles] + ["tailscale0"]

    def other_vpns(self, own: str) -> dict[str, str]:
        """{interface: name} of every OTHER VPN that could carry traffic (WireGuard list + home VPN)."""
        d = {q["interface"]: q.get("name") or q["interface"] for q in self.profiles if q["interface"] != own}
        d["tailscale0"] = self.home.get("name") or "Home VPN"
        return d

    def why_server(self, p: dict, pr, full_on: bool) -> list[tuple]:
        """The "why?" lines when the server never answers: local network, internet, server name,
        route through another VPN, and this device's public key to compare with the server."""
        rows = diagnose.local_rows(pr, self.skip_devs(), INTERNET_TEST, full_tunnel_on=full_on)
        rows += diagnose.endpoint_rows(pr, p.get("endpoints"))
        rows += diagnose.route_rows(pr, p.get("endpoints"), p["interface"], self.other_vpns(p["interface"]))
        key = p.get("public_key")
        rows.append(("info", TX.PUBKEY_ROW.format(key=key), TX.PUBKEY_DETAIL, TX.PUBKEY_FIX) if key
                    else ("info", TX.PUBKEY_UNKNOWN, "", TX.PUBKEY_UNKNOWN_FIX))
        return rows

    def target_rows(self, p: dict) -> list[tuple]:
        """Targets that are networks (entered before 0.8.3) – they never answer, so say it instead of '✗ not reachable'."""
        return [("fail", TX.TARGET_IS_NETWORK.format(name=c.split("=", 1)[0], target=c.split("=", 1)[1]), "", TX.TARGET_IS_NETWORK_FIX)
                for c in p.get("checks") or [] if profiles.target_is_network(c.split("=", 1)[1])]

    def wg_steps(self, p: dict) -> list[tuple]:
        """Fixed order for one WireGuard VPN: 1 server answers · 2 data both ways · 3 internet/networks ·
        (address clash) · DNS in the tunnel · your targets · deep test. The first ✗ is where the problem is.
        Lines without a number under a step = "why?" (diagnose.py)."""
        rows = []; add = lambda *r: rows.append(r)
        why = lambda rs: rows.extend((*r, True) for r in rs)      # sub-rows: no number
        i = p["interface"]; pr = self.probe()
        if profiles.needs_config(p):                              # came by sync (0.8): nothing to check yet
            return [("info", TX.NOCONF_ROW, TX.NOCONF_DETAIL, TX.NOCONF_FIX)]
        if p.get("removed_elsewhere"):
            add("warn", TX.REMOVED_ELSEWHERE, "", TX.REMOVED_ELSEWHERE_FIX)
        if not wg_up(i):
            self.wg_hs[i] = None; self.wg_check_bytes.pop(i, None); self.deep.pop(i, None)
            if i in self.safety:
                add("fail", L("Server answers?  NO – switched off for safety", "Server antwortet?  NEIN – zur Sicherheit ausgeschaltet"),
                    self.safety[i], TX.NO_ANSWER_FIX)
                why(self.why_server(p, pr, full_on=False))
            else:
                add("info", L("Switched off", "Ausgeschaltet"), "", L("Enter = switch on", "Enter = einschalten"))
                rows.extend(resolvconf_rows(p))
            rows.extend(diagnose.clash_rows(pr, self.skip_devs(), p, on=False))
            rows.extend(diagnose.sibling_rows(p, self.profiles, set()))
            rows.extend(self.target_rows(p))
            return rows
        hs = wg_handshake_age(i); self.wg_hs[i] = hs
        if hs is None:
            add("info", L("Server answers?  can't see", "Server antwortet?  nicht sichtbar"), "", L("run: mazewalker --setup (adds the permission)", "ausführen: mazewalker --setup (fügt die Berechtigung hinzu)"))
        elif hs == -1:
            add("fail", L("Server answers?  NEVER", "Server antwortet?  NIE"), L("this device sends, nothing comes back", "dieses Gerät sendet, nichts kommt zurück"), TX.NO_ANSWER_FIX)
            why(self.why_server(p, pr, full_on=bool(p.get("full_tunnel"))))
        elif hs > HANDSHAKE_STALE_S:
            add("warn", L(f"Server answers?  last {iso_in(hs)} ago", f"Server antwortet?  zuletzt vor {iso_in(hs)}"), L("normal when idle", "normal, wenn nichts läuft"), L("if pages hang: off/on", "wenn Seiten hängen: aus/an"))
        else:
            add("ok", L(f"Server answers  ({iso_in(hs)} ago)", f"Server antwortet  (vor {iso_in(hs)})"), "", "")
        answered = hs is not None and hs >= 0
        now_b = wg_bytes(i); prev_b = self.wg_check_bytes.get(i); self.wg_check_bytes[i] = now_b
        if answered:
            d = diagnose.data_row(diagnose.data_flow(prev_b, now_b), *(now_b[k] - (prev_b or now_b)[k] for k in (0, 1)))
            if d: add(*d)
        if p.get("full_tunnel"):
            if not answered:
                add("info", L("Internet through the VPN?  – (step 1 first)", "Internet über das VPN?  – (erst Schritt 1)"), "", "")
            else:
                okk = tcp(*INTERNET_TEST.rsplit(":", 1))
                add("ok" if okk else "fail", L(f"Internet through the VPN  {'works' if okk else 'NOT working'}", f"Internet über das VPN  {'geht' if okk else 'geht NICHT'}"),
                    L("full tunnel: ALL traffic goes through it", "voller Tunnel: ALLER Verkehr läuft darüber"),
                    "" if okk else L("the VPN server doesn't pass traffic to the internet – ask its admin, or switch off", "der VPN-Server leitet nicht ins Internet weiter – Admin fragen oder ausschalten"))
        else:
            nets = p.get("networks") or []
            add("info", L("Through the VPN: only ", "Über das VPN: nur ") + (", ".join(nets) if nets else L("the networks in its config", "die Netze aus der Konfiguration")),
                L("everything else uses your normal internet", "alles andere nutzt dein normales Internet"), "")
        rows.extend(diagnose.clash_rows(pr, self.skip_devs(), p, on=True))
        rows.extend(diagnose.sibling_rows(p, self.profiles, {q["interface"] for q in self.profiles if wg_up(q["interface"])}))
        if answered:
            rows.extend(diagnose.dns_rows(pr, p.get("dns") or []))
        rows.extend(self.target_rows(p))
        for c in p.get("checks") or []:
            cname, hp = c.split("=", 1)
            if profiles.target_is_network(hp):
                continue                                  # already shown by target_rows
            if not answered:
                add("info", f"{cname}  {hp}  –", "", ""); continue
            okk = reach(hp)
            add("ok" if okk else "fail", f"{cname}  {hp}  {L('reachable', 'erreichbar') if okk else L('NOT reachable', 'NICHT erreichbar')}", "",
                "" if okk else L("wrong address, target off, or not allowed for this VPN client", "falsche Adresse, Ziel aus, oder für diesen VPN-Client nicht freigegeben"))
        if not p.get("checks"):
            add("info", L("Your targets: none", "Deine Ziele: keine"), "", L("e = edit → targets (optional)", "e = bearbeiten → Ziele (optional)"))
        rows.extend(self.deep.get(i, []))
        return rows

    def _set_steps(self, steps):
        self.steps = steps; self.checked_at = time.strftime("%H:%M:%S")
        now = {k: diagnose.first_problem(r) for k, r in steps.items()}
        try:
            history.record({k: f[:2] if f else None for k, f in now.items()})
        except OSError:
            pass                                      # history is a bonus – a read-only home must not stop the checks
        self.tell_changes({k: (f if f or self.conn_on(k) else "off") for k, f in now.items()})
        self.render_detail(); self.render_header(); self.render_vpns()

    def conn_on(self, key: str) -> bool:
        """Switched on (or trying to be)? Off by the user = no news, even if it was broken before."""
        if key == HOME:
            return self.st.get("BackendState") not in ("Stopped", None)
        return wg_up(key) or key in self.safety

    def tell_changes(self, now: dict):
        """Desktop message when a connection breaks or works again (notify.py). Falls back to the in-window message."""
        broke, back = notify.changes(self.problems, now)
        t = time.time()
        for k, f in now.items():
            if isinstance(f, tuple):
                self.problem_since.setdefault(k, t)
        for k in broke:
            n, title, cause = now[k]
            head, body = TX.NOTE_DROP.format(name=self.conn_name(k), step=n), title + (f"\n{TX.WHY_CAUSE}{cause}" if cause else "")
            if not notify.desktop(head, body, urgent=True):
                self.notify(body, title=head, severity="error", timeout=12)
        for k in back:
            dur = iso_in(int(t - self.problem_since.get(k, t)))
            if notify.NOTIFY_BACK:
                head, body = TX.NOTE_BACK.format(name=self.conn_name(k)), TX.NOTE_BACK_BODY.format(dur=dur)
                if not notify.desktop(head, body):
                    self.notify(body, title=head, timeout=8)
        for k, f in now.items():
            if not isinstance(f, tuple):
                self.problem_since.pop(k, None)
        self.problems = now

    def render_detail(self):
        rows = self.steps.get(self.sel or "", [])
        s = Text()
        if not self.sel:
            s.append(TX.NO_PROFILES, style="dim")
        icon = {"ok": ("✓", "green"), "warn": ("!", "yellow"), "fail": ("✗", "bold red"), "info": ("·", "dim")}
        n = 0
        for row in rows:
            state, title, detail, fix = row[:4]
            i, c = icon[state]
            if diagnose.is_sub(row):                  # "why?" line under the step above
                s.append("     └ ", style="dim"); s.append(f"{i} ", style=c); s.append(title + "\n", style="bold" if state == "fail" else "")
                pad = "         "
            else:
                n += 1
                s.append(f" {n} ", style="bold"); s.append(f"{i} ", style=c); s.append(title + "\n", style="bold" if state == "fail" else "")
                pad = "      "
            if detail: s.append(f"{pad}{detail}\n", style="dim")
            if fix:
                for line in fix.split("\n"):
                    s.append(f"{pad}→ {line}\n", style="cyan")
        if rows:
            fp = diagnose.first_problem(rows)
            s.append("\n" + (L(f"Problem at step {fp[0]}.", f"Problem bei Schritt {fp[0]}.") + (f"  {TX.WHY_CAUSE}{fp[2]}" if fp[2] else "")
                             if fp else L("No problem found.", "Kein Problem gefunden.")),
                     style="bold red" if fp else "green")
            s.append(f"  ·  {self.checked_at}  ·  c = {L('check now', 'jetzt prüfen')}", style="dim")
            last = next((e for e in reversed(history.load().get(self.sel or "", [])) if e.get("end") is not None), None)
            if last:
                d = history.duration(last)
                s.append("\n" + TX.HIST_LAST.format(start=time.strftime("%d.%m. %H:%M", time.localtime(last["start"])),
                                                     dur=iso_in(d) if d is not None else "?", step=last["step"]), style="dim")
            hints = [TX.HIST_HINT] + ([TX.DEEP_HINT] if self.sel != HOME else [])
            s.append("\n" + "  ·  ".join(hints), style="dim")
        self.query_one("#detail-body", Static).update(s)

    def conn_state(self, key: str) -> tuple[str, str]:
        """(short status text, style) for the connections list and the header."""
        if key == HOME:
            state = self.st.get("BackendState", "?")
            return {"Running": (L("connected", "verbunden"), "green"), "Stopped": (L("off", "aus"), "dim")}.get(state, (state, "yellow"))
        if profiles.needs_config(self.sel_profile_of(key) or {}):
            return TX.NOCONF_STATE, "dim"
        if not wg_up(key):
            return (L("off – safety", "aus – Sicherheit"), "bold red") if key in self.safety else (L("off", "aus"), "dim")
        hs = self.wg_hs.get(key)
        if hs == -1: return L("no answer", "keine Antwort"), "bold red"
        if hs is None: return L("on", "an"), "yellow"
        return (L("connected", "verbunden"), "green") if hs <= HANDSHAKE_STALE_S else (L("quiet", "ruhig"), "yellow")

    @work(thread=True, exclusive=True, group="log")
    def read_log(self):
        rc, out = run(["journalctl", "-u", "tailscaled", "-n", "40", "--no-pager", "-o", "short-iso"])
        lines = [l for l in out.splitlines() if l.strip()][-40:]
        self.call_from_thread(self._set_log, lines, rc)

    def _set_log(self, lines, rc):
        s = Text()
        if rc != 0 and not lines:
            s.append(TX.LOG_NO_READ, style="dim")
        h = max(self.query_one("#log").size.height - 2, 3)
        for l in lines[-h:]:
            low = l.lower()
            style = "red" if any(w in low for w in ("error", "fail", "denied", "unauthorized")) else "yellow" if "warn" in low else "dim"
            s.append(re.sub(r"^\S+\s+\S+\s+", "", l)[:300] + "\n", style=style)
        self.query_one("#log-body", Static).update(s)

    # ------------------------------------------------------------ render
    def render_header(self):
        h = Text(); h.append(f" MazeWalker {VERSION} ", style="bold reverse"); h.append(f"  {socket.gethostname()}  ", style="bold")
        keys = ([HOME] if self.has_home else []) + [p["interface"] for p in self.profiles]
        for k in keys:
            txt, style = self.conn_state(k)
            sym = "●" if style == "green" else "✗" if "red" in style else "○" if style == "dim" else "●"
            h.append(f"{sym} {self.conn_name(k)}  ", style=style)
        h.append(f"  ↓ {human(self.rx[-1], True)}", style="green"); h.append(f"  ↑ {human(self.tx[-1], True)}", style="yellow")
        if self.sync_msg:
            h.append(f"   {self.sync_msg}", style="bold red" if "!" in self.sync_msg else "dim")
        h.append(f"   {time.strftime('%H:%M:%S')}", style="dim")
        self.query_one("#header", Static).update(h)

    def conn_name(self, key: str) -> str:
        if key == HOME:
            return self.home.get("name") or L("Home VPN", "Heim-VPN")
        p = next((p for p in self.profiles if p["interface"] == key), {})
        return p.get("name") or key

    def render_peers(self):
        t = self.query_one("#table", DataTable); keep = t.cursor_row; t.clear()
        users = {str(k): v.get("LoginName", "").rstrip("@") for k, v in (self.st.get("User") or {}).items()}
        peers = sorted((self.st.get("Peer") or {}).values(), key=lambda p: (not p.get("Online"), p.get("HostName") or ""))
        for p in peers:
            k = p.get("ID") or p.get("HostName"); rx, tx = self.rates.get(k, (0.0, 0.0))
            routes = [r for r in (p.get("PrimaryRoutes") or [])]
            conn = Text(TX.DIRECT, style="green") if p.get("CurAddr") else Text(TX.RELAY.format(r=p.get('Relay')), style="yellow") if p.get("Relay") and p.get("Online") else Text("–", style="dim")
            name = (p.get("HostName") or "?") + (TX.SHARES_HOME if routes else "")
            cells = {" ": Text("●", style="green") if p.get("Online") else Text("○", style="dim"), "device": name,
                     "user": users.get(str(p.get("UserID")), ""), "vpn ip": next((ip for ip in p.get("TailscaleIPs") or [] if "." in ip), "-"),
                     "connection": conn, "↓/s": Text(human(rx, True), style="green" if rx > 1024 else "dim"),
                     "↑/s": Text(human(tx, True), style="yellow" if tx > 1024 else "dim"), "handshake": iso_ago(p.get("LastHandshake"))}
            t.add_row(*[cells[c] for c in self.cols], key=next((ip for ip in p.get("TailscaleIPs") or [] if "." in ip), k))
        if t.row_count:
            t.move_cursor(row=min(max(keep, 0), t.row_count - 1))

    def render_graph(self):
        w = max(self.query_one("#traffic").size.width - 4, 10)
        rx, tx = list(self.rx)[-w:], list(self.tx)[-w:]
        self.query_one("#lbl-rx", Label).update(Text.assemble((TX.G_IN, "bold green"), human(rx[-1], True), (TX.G_PEAK, "dim"), human(max(rx), True)))
        self.query_one("#spark-rx", Sparkline).data = rx
        self.query_one("#lbl-tx", Label).update(Text.assemble((TX.G_OUT, "bold yellow"), human(tx[-1], True), (TX.G_PEAK, "dim"), human(max(tx), True)))
        self.query_one("#spark-tx", Sparkline).data = tx

    def render_vpns(self):
        t = self.query_one("#vpn-table", DataTable); t.clear()
        keys = ([HOME] if self.has_home else []) + [p["interface"] for p in self.profiles]
        for k in keys:
            txt, style = self.conn_state(k)
            if k == HOME:
                rx, tx = getattr(self, "home_rate", (0.0, 0.0)); tun = L("home", "Heim")
            else:
                rx, tx = self.wg_rate.get(k, (0.0, 0.0))
                tun = L("full", "voll") if (self.sel_profile_of(k) or {}).get("full_tunnel") else L("split", "geteilt")
            on = style != "dim" and "off" not in txt and "aus" not in txt
            t.add_row(Text("●" if on else "○", style="green" if style == "green" else style if on else "dim"), self.conn_name(k),
                      Text(txt, style=style), tun, Text(human(rx, True), style="green" if rx > 1024 else "dim"), key=k)
        t.add_row(Text("+", style="cyan"), Text(L("add a VPN …", "VPN hinzufügen …"), style="cyan"), "", "", "", key="+")
        if self.sel in keys:
            t.move_cursor(row=keys.index(self.sel))

    def sel_profile_of(self, key: str) -> dict | None:
        return next((p for p in self.profiles if p["interface"] == key), None)

    @on(DataTable.RowHighlighted)
    def hl(self, e):
        if not e.row_key:
            return
        if e.data_table.id == "vpn-table":
            if e.row_key.value != "+" and e.row_key.value != self.sel:
                self.sel = e.row_key.value; self.show_sel()
        else:
            self.selected_ip = e.row_key.value

    @on(DataTable.RowSelected, "#vpn-table")
    def vpn_enter(self, e):
        if e.row_key and e.row_key.value == "+":
            self.action_add()
        elif e.row_key:
            self.sel = e.row_key.value; self.action_toggle_sel()

    # ------------------------------------------------------------ actions
    def action_toggle_sel(self):
        if self.sel == HOME:
            (self.action_down if self.st.get("BackendState") == "Running" else self.action_up)()
        elif self.sel:
            self.action_wg()

    def action_maximize(self):
        if self.screen.maximized: self.screen.minimize(); return
        w = self.focused
        while w is not None and not isinstance(w, Panel): w = w.parent
        self.screen.maximize(w or self.query_one("#detail"))
    def action_checks(self):
        self.run_checks(); self.notify(TX.CHECKING, timeout=2)

    async def ts_cmd(self, what: str, args: list[str]):
        if not await self.push_screen_wait(Confirm(what, " ".join(args))):
            return
        rc, out = run(args, timeout=60)
        kind = ts_outcome(rc, out)
        if kind == "denied":
            self.notify(TX.NEEDS_ROOT, title=TX.NOT_ALLOWED, severity="error", timeout=12)
        elif kind == "register":
            await self.push_screen_wait(TextView(L("Register this device", "Dieses Gerät anmelden"), f"{out}\n\n{TX.HOME_REGISTER}"))
        elif kind == "ok":
            self.notify(out or TX.DONE, title=TX.DONE, timeout=8)
        else:                                          # a failure is never shown as "done" or as a registration
            hint = f"\n\n→ {TX.HOME_FLAGS_MISMATCH}" if kind == "flags" else ""
            await self.push_screen_wait(TextView(f"{TX.FAILED} ({rc})", f"{out}{hint}"))
        self.poll(); self.run_checks()

    @work
    async def action_up(self):
        h = self.home
        await self.ts_cmd(L(f"Connect {h['name']}?", f"{h['name']} verbinden?"), home_up_args(h, self.st.get("BackendState")))
    @work
    async def action_down(self):
        await self.ts_cmd(TX.HOME_DOWN_ASK, [TS, "down"])

    @work
    async def action_wg(self):
        if not wg_present():
            self.notify(TX.WG_MISSING.format(how=how("wg-quick", "wireguard-tools")), severity="error", timeout=10); return
        p = self.sel_profile()
        if not p:
            return
        if profiles.needs_config(p):
            self.action_add(p); return
        i, name = p["interface"], p.get("name") or p["interface"]
        on = wg_up(i)
        if not on and resolvconf_rows(p):              # would fail halfway – say why instead
            r = resolvconf_rows(p)[0]; self.notify(r[3], title=r[1], severity="error", timeout=14); return
        other = next((o for o in self.profiles if o is not p and o.get("full_tunnel") and wg_up(o["interface"])), None)
        if not on and p.get("full_tunnel") and other:
            what = TX.SECOND_FULL.format(other=other.get("name") or other["interface"], name=name)
        else:
            what = (L(f"Switch {name} OFF?", f"{name} AUSschalten?") if on else L(f"Switch {name} ON?", f"{name} EINschalten?") +
                    (("\n" + TX.FULL_ON_NOTE.format(s=SAFETY_WAIT_S)) if p.get("full_tunnel") else ""))
        cmd = ["wg-quick", "down" if on else "up", i]
        if not await self.push_screen_wait(Confirm(what, "sudo " + " ".join(cmd))):
            return
        rc, out = run(["sudo", "-n", *cmd], timeout=30)
        if rc != 0 and ("password" in out.lower() or "a terminal is required" in out.lower()):
            with self.suspend():                     # no sudo rule yet → ask for the password once, in the terminal
                print("\n" + (TX.WG_SUDO_STOP if on else TX.WG_SUDO_START).format(name=name) + "\n")
                rc = subprocess.run(["sudo", *cmd]).returncode
            out = TX.DONE if rc == 0 else TX.FAILED_SEE_ABOVE
        if rc == 0:
            self.safety.pop(i, None)
            self.notify((TX.WG_NOW_OFF if on else TX.WG_NOW_ON).format(name=name), timeout=5)
            if not on:
                self.safety_watch(p)
        else:
            tail = "\n".join(out.splitlines()[-4:])
            self.notify(tail or TX.FAILED_SHORT, title=TX.FAILED, severity="error", timeout=12)
        self.wg_prev.pop(i, None); self.poll(); self.run_checks()

    @work(thread=True)
    def safety_watch(self, p: dict):
        """Right after switching on: knock (a ping into the tunnel) and wait for the first server answer.
        Full tunnel + no answer after SAFETY_WAIT_S → switch off again, so the internet comes back.
        Split tunnel: only marked as problem (your internet is not affected)."""
        i, name = p["interface"], p.get("name") or p["interface"]
        target = knock_target(p)
        t0 = time.time()
        while time.time() - t0 < SAFETY_WAIT_S:
            if int(time.time() - t0) % KNOCK_EVERY_S == 0 and target:
                run(["ping", "-c", "1", "-W", "1", target], timeout=3)
            hs = wg_handshake_age(i)
            if hs is None or hs >= 0 or not wg_up(i):
                self.call_from_thread(self.run_checks); return
            time.sleep(1)
        if p.get("full_tunnel"):
            run(["sudo", "-n", "wg-quick", "down", i], timeout=30)
            self.safety[i] = TX.SAFETY_OFF.format(s=SAFETY_WAIT_S)
            self.call_from_thread(self.notify, TX.SAFETY_OFF.format(s=SAFETY_WAIT_S), title=name, severity="error", timeout=15)
        self.call_from_thread(self.run_checks)

    @work
    async def action_add(self, preset: dict | None = None):
        """Add a WireGuard VPN from a .conf file: pick → check → one sudo call (root_add.sh).
        preset = an entry that came by sync without a config: name, short name and targets are prefilled."""
        if not wg_present():
            self.notify(TX.WG_MISSING.format(how=how("wg-quick", "wireguard-tools")), severity="error", timeout=10); return
        path = await self.push_screen_wait(PickConf())
        if not path:
            return
        try:
            text = Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            self.notify(T["CONF_READ"], severity="error", timeout=8); return
        info = wgconf.inspect(text)
        if not info.ok:
            self.notify(T[info.error], severity="error", timeout=10); return
        res = await self.push_screen_wait(AddVpn(path, text, info, preset))
        if not res:
            return
        prof, user = res["profile"], os.environ.get("USER", "")
        rc = self.root_add(prof["interface"], res["text"], sudo_rule_text(user, prof["interface"]))
        if rc != 0:
            self.notify(T["ROOT_EXISTS" if rc == 3 else "ROOT_RULE" if rc == 4 else "ROOT_FAILED"], severity="error", timeout=12); return
        profiles.add(prof)
        self.profiles = profiles.load(); self.sel = prof["interface"]
        self.render_vpns(); self.show_sel(); self.run_checks(); self.sync_bg()
        await self.push_screen_wait(TextView(L("Added", "Hinzugefügt"), TX.ADDED))

    def root_add(self, iface: str, conf_text: str, rule_text: str) -> int:
        """Write config + sudo rule via root_add.sh. Temp files are private (0600) and removed afterwards."""
        tmpdir = tempfile.mkdtemp(prefix="mazewalker-", dir=os.environ.get("XDG_RUNTIME_DIR") or None)
        conf, rule = os.path.join(tmpdir, "wg.conf"), os.path.join(tmpdir, "rule")
        try:
            for f, body in ((conf, conf_text), (rule, rule_text)):
                fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "w") as fh: fh.write(body)
            with self.suspend():
                print("\n" + TX.SUDO_ASK + "\n")
                return subprocess.run(["sudo", "bash", ROOT_HELPER, iface, conf, rule]).returncode
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)   # our own temp copy (holds the key) – not user data

    @work
    async def action_export(self):
        """b: write VPN list + home settings (+ configs if wanted) to one file."""
        opt = await self.push_screen_wait(ExportDlg())
        if not opt:
            return
        configs = None
        if opt["configs"] and self.profiles:
            configs = {}
            with self.suspend():
                print("\n" + TX.EXP_READ + "\n")
                for p in self.profiles:
                    r = subprocess.run(["sudo", "cat", f"/etc/wireguard/{p['interface']}.conf"], stdout=subprocess.PIPE, text=True)
                    if r.returncode == 0 and r.stdout.strip():
                        configs[p["interface"]] = r.stdout
        try:
            text = vault.pack(self.home if profiles.has_home() else None, self.profiles, configs, opt["password"])
        except ImportError:
            self.notify(T["VAULT_NO_LIB"], severity="error", timeout=10); return
        except ValueError as e:
            self.notify(T.get(str(e), str(e)), severity="error", timeout=10); return
        try:
            fd = os.open(opt["path"], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)   # never overwrite an existing file
            with os.fdopen(fd, "w") as fh: fh.write(text)
        except OSError:
            self.notify(T["VAULT_WRITE"] + f"  ({opt['path']} – " + L("exists already?", "gibt es schon?") + ")", severity="error", timeout=10); return
        what = L(f"{len(self.profiles)} VPN(s)", f"{len(self.profiles)} VPN(s)") + (L(f", {len(configs)} config(s) with keys", f", {len(configs)} Konfiguration(en) mit Schlüsseln") if configs else "") + \
               (L(", encrypted", ", verschlüsselt") if opt["password"] else L(", NOT encrypted", ", NICHT verschlüsselt"))
        await self.push_screen_wait(TextView(L("Exported", "Exportiert"), TX.EXP_DONE.format(path=opt["path"], what=what)))

    @work
    async def action_import(self):
        """i: read an export file and add what's new. Nothing existing is overwritten."""
        path = await self.push_screen_wait(PickVault())
        if not path:
            return
        try:
            text = Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            self.notify(T["CONF_READ"], severity="error", timeout=8); return
        pw = ""
        if vault.is_encrypted(text):
            pw = await self.push_screen_wait(AskPassword())
            if pw is None:
                return
        try:
            data = vault.unpack(text, pw)
        except ImportError:
            self.notify(T["VAULT_NO_LIB"], severity="error", timeout=10); return
        except (ValueError, KeyError, TypeError) as e:
            self.notify(T.get(str(e), T["VAULT_NOT_OURS"]), severity="error", timeout=10); return
        pl = vault.plan(data, [p["interface"] for p in self.profiles], profiles.has_home())
        lines = [TX.IMP_SUMMARY.format(created=data.get("created") or "?")]
        if pl["add"]: lines.append("  + " + TX.IMP_ADD + ", ".join(p.get("name") or p["interface"] for p in pl["add"]))
        if pl["skip"]: lines.append("  · " + TX.IMP_SKIP + ", ".join(p.get("name") or p["interface"] for p in pl["skip"]))
        if pl["home"]: lines.append("  + " + TX.IMP_HOME)
        if pl["home_skipped"]: lines.append("  · " + TX.IMP_HOME_SKIP)
        if pl["configs"]: lines.append("  🔑 " + TX.IMP_CONF.format(names=", ".join(pl["configs"])))
        elif pl["add"]: lines.append("  " + TX.IMP_NOCONF)
        if not pl["add"] and not pl["home"]:
            self.notify(TX.IMP_NOTHING, timeout=6); return
        if not await self.push_screen_wait(Confirm("\n".join(lines))):
            return
        added = 0
        if pl["configs"]:
            user = os.environ.get("USER", "")
            jobs = [(i, wgconf.strip_hooks(t), sudo_rule_text(user, i)) for i, t in pl["configs"].items()
                    if wgconf.inspect(t).ok and not wgconf.iface_error(i)]
            results = self.root_add_many(jobs)
            ok_ifaces = {i for i, rc in results.items() if rc == 0}
        else:
            ok_ifaces = set()
        for p in pl["add"]:
            if p["interface"] in pl["configs"] and p["interface"] not in ok_ifaces:
                continue                                  # config failed to install → don't list a VPN that can't work
            if p["interface"] in ok_ifaces:
                ci = wgconf.inspect(pl["configs"][p["interface"]]); p["endpoints"], p["public_key"] = ci.endpoints, ci.public_key
            p["config_here"] = p["interface"] in ok_ifaces       # list only → shown as "no config here" (Enter adds it)
            if profiles.add(dict(p)) == "":
                added += 1
        if pl["home"]:
            profiles.save_home({**profiles.HOME_DEFAULT, **pl["home"]})
        self.profiles = profiles.load(); self.home = profiles.load_home()
        self.render_vpns(); self.show_sel(); self.run_checks(); self.sync_bg()
        failed = [i for i in pl["configs"] if i not in ok_ifaces]
        self.notify(TX.IMP_DONE.format(n=added) + (("\n✗ " + ", ".join(failed)) if failed else ""), severity="error" if failed else "information", timeout=10)

    def root_add_many(self, jobs: list[tuple[str, str, str]]) -> dict[str, int]:
        """Several configs + rules in one sudo session (password once). {interface: exit code of root_add.sh}."""
        tmpdir = tempfile.mkdtemp(prefix="mazewalker-", dir=os.environ.get("XDG_RUNTIME_DIR") or None)
        out = {}
        try:
            with self.suspend():
                print("\n" + TX.IMP_ROOT + "\n")
                for n, (iface, conf_text, rule_text) in enumerate(jobs):
                    conf, rule = os.path.join(tmpdir, f"{n}.conf"), os.path.join(tmpdir, f"{n}.rule")
                    for f, body in ((conf, conf_text), (rule, rule_text)):
                        fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                        with os.fdopen(fd, "w") as fh: fh.write(body)
                    out[iface] = subprocess.run(["sudo", "bash", ROOT_HELPER, iface, conf, rule]).returncode
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)   # our own temp copies (hold keys) – not user data
        return out

    @work
    async def action_remove(self):
        p = self.sel_profile()
        if not p:
            return
        if await self.push_screen_wait(Confirm(TX.REMOVE_ASK.format(name=p.get("name") or p["interface"], iface=p["interface"]))):
            sync.remember_delete(p["interface"])           # other devices learn it on the next sync (if set up)
            profiles.remove(p["interface"]); self.profiles = profiles.load()
            self.sel = HOME if self.has_home else (self.profiles[0]["interface"] if self.profiles else None)
            self.render_vpns(); self.show_sel(); self.run_checks(); self.sync_bg()

    @work
    async def action_edit(self):
        """e: edit the selected connection (home VPN settings, or a WireGuard VPN incl. its config)."""
        if self.sel == HOME:
            new = await self.push_screen_wait(EditHome(self.home))
            if new is not None:
                profiles.save_home(new); self.home = profiles.load_home()
                self.notify(TX.HOME_RECONNECT, timeout=6); self.show_sel(); self.render_vpns(); self.run_checks(); self.sync_bg()
            return
        p = self.sel_profile()
        if not p:
            return
        i = p["interface"]; path = f"/etc/wireguard/{i}.conf"
        with self.suspend():
            print("\n" + TX.EDIT_READ + "\n")
            r = subprocess.run(["sudo", "cat", path], stdout=subprocess.PIPE, text=True)   # key stays in memory only
        if r.returncode != 0 or not r.stdout.strip():
            self.notify(TX.EDIT_NO_READ, severity="error", timeout=8); return
        text = r.stdout; cur = wgconf.settings(text)
        res = await self.push_screen_wait(EditVpn(p, cur))
        if res is None:
            return
        new_text = wgconf.apply_edits(text, res["allowed"], res["dns"], res["mtu"])
        changed = new_text != text
        if changed and self.root_write(i, new_text) != 0:
            self.notify(TX.EDIT_FAILED, severity="error", timeout=10); return
        info = wgconf.inspect(new_text)
        profiles.update(i, {"name": res["name"], "checks": res["checks"], "full_tunnel": info.full_tunnel,
                            "networks": info.allowed_ips, "dns": info.dns, "endpoints": info.endpoints, "public_key": info.public_key})
        self.profiles = profiles.load(); self.show_sel(); self.render_vpns(); self.run_checks(); self.sync_bg()
        if changed and wg_up(i) and await self.push_screen_wait(Confirm(TX.EDIT_RESTART.format(name=res["name"]))):
            run(["sudo", "-n", "wg-quick", "down", i], timeout=30)
            rc, out = run(["sudo", "-n", "wg-quick", "up", i], timeout=30)
            if rc == 0:
                self.safety_watch(self.sel_profile())
            else:
                self.notify("\n".join(out.splitlines()[-4:]) or TX.FAILED_SHORT, title=TX.FAILED, severity="error", timeout=12)
            self.poll(); self.run_checks()

    def root_write(self, iface: str, conf_text: str) -> int:
        """Replace /etc/wireguard/<iface>.conf via root_edit.sh (old one kept as .bak-<time>)."""
        tmpdir = tempfile.mkdtemp(prefix="mazewalker-", dir=os.environ.get("XDG_RUNTIME_DIR") or None)
        conf = os.path.join(tmpdir, "wg.conf")
        try:
            fd = os.open(conf, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as fh: fh.write(conf_text)
            with self.suspend():
                print("\n" + TX.EDIT_WRITE + "\n")
                return subprocess.run(["sudo", "bash", ROOT_EDIT, iface, conf]).returncode
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)   # our own temp copy (holds the key) – not user data

    @work(thread=True, exclusive=True, group="deep")
    def action_deep(self):
        """t: slow tests for the selected WireGuard VPN (~30 s): biggest packet that gets through + stall pattern.
        Results stay in the step list until the VPN goes off."""
        p = self.sel_profile()
        if not p:
            return
        i = p["interface"]
        if not wg_up(i) or self.wg_hs.get(i) == -1:          # None = handshake not visible – test anyway
            self.call_from_thread(self.notify, TX.DEEP_NEEDS_ON, severity="warning", timeout=6); return
        self.call_from_thread(self.notify, TX.DEEP_RUNNING, timeout=8)
        pr, target = self.probe(), diagnose.deep_target(p, knock_target(p))
        rows = diagnose.mtu_rows(pr, target, diagnose.iface_mtu(i)) + diagnose.stall_rows(pr, target)
        stamp = time.strftime("%H:%M")
        self.deep[i] = [(st, f"{TX.DEEP_TITLE} {stamp}: {t}", d, f) for st, t, d, f in rows]
        self.call_from_thread(self.run_checks)

    @work
    async def action_history(self):
        """h: drop history of the selected connection, newest first."""
        if not self.sel:
            return
        evs = list(reversed(history.load().get(self.sel, [])))
        body = Text()
        if not evs:
            body.append(TX.HIST_NONE, style="dim")
        for e in evs:
            d = history.duration(e)
            dur = TX.HIST_UNKNOWN if e.get("end") == "?" else (TX.HIST_NOW + f" ({iso_in(d)})" if e.get("end") is None else iso_in(d))
            body.append(time.strftime("%d.%m.%Y %H:%M", time.localtime(e["start"])), style="bold")
            body.append(f"   {dur}\n", style="bold red" if e.get("end") is None else "")
            body.append(f"   {L('step', 'Schritt')} {e.get('step')}: {e.get('title', '')}\n\n", style="dim")
        await self.push_screen_wait(TextView(TX.HIST_TITLE.format(name=self.conn_name(self.sel)), body))

    # ------------------------------------------------------------ sync (0.8)
    def sync_core(self, interactive: bool, joining: bool = False, state: dict | None = None) -> tuple[dict | None, "sync.SyncError | None"]:
        """One sync round (any thread). Never touches the screen. Returns (report, error)."""
        with self.sync_lock:
            st = state if state is not None else (sync.load_state() if self.sync_state else {})   # file = truth (x writes removals there)
            if not st:
                return None, None
            way = sync_git.GitWay(st["remote"], st.get("branch", sync_git.DEFAULT_BRANCH), interactive=interactive)
            try:
                rep = sync.sync_once(way, st, profiles.load(), profiles.load_home() if profiles.has_home() else None, joining,
                                     save=lambda ps, h: profiles.save(ps, home=h))
            except sync.SyncError as e:
                return None, e
            sync.save_state(st)
            if state is None:
                self.sync_state = st
            return rep, None

    @work(thread=True, exclusive=True, group="sync")
    def sync_bg(self):
        """Quiet sync: at start, every SYNC_EVERY_S and after each change. Never asks for a passphrase."""
        if self.sync_state:
            rep, err = self.sync_core(interactive=False)
            self.call_from_thread(self.after_sync, rep, err, True)

    def sync_report(self, rep: dict) -> str:
        parts = [f(n=len(rep[k])) for k, f in (("added", TX.SYNC_ADDED.format), ("updated", TX.SYNC_UPDATED.format),
                                                  ("removed", TX.SYNC_REMOVED.format), ("marked", TX.SYNC_MARKED.format)) if rep[k]]
        if rep["home"]:
            parts.append(TX.SYNC_HOME)
        return TX.SYNC_DONE.format(what=" · ".join(parts)) if parts else TX.SYNC_NOTHING

    def after_sync(self, rep: dict | None, err, quiet: bool):
        """Back on screen: reload what sync changed, update header, tell the user (quiet = only news)."""
        if err:
            self.sync_msg, self.sync_err = "⇅ ! s", sync_error_text(err)
            if not quiet:
                self.notify(self.sync_err, title=TX.SYNC_FAILED, severity="error", timeout=12)
        elif rep is not None:
            self.sync_msg, self.sync_err = f"⇅ {time.strftime('%H:%M')}", ""
            news = sync.changed_anything(rep)
            if news:
                self.profiles = profiles.load(); self.home = profiles.load_home()
                if self.sel not in ([HOME] if self.has_home else []) + [p["interface"] for p in self.profiles]:
                    self.sel = HOME if self.has_home else (self.profiles[0]["interface"] if self.profiles else None)
                self.render_vpns(); self.show_sel(); self.run_checks()
            if news or not quiet:
                self.notify(self.sync_report(rep), timeout=8)
        self.render_header()

    async def sync_now(self, joining: bool = False, state: dict | None = None) -> tuple[dict | None, object]:
        """s: try quietly first; if git needs your key passphrase, run again in the terminal so you can type it."""
        self.notify(TX.SYNC_RUNNING, timeout=3)
        rep, err = await asyncio.to_thread(self.sync_core, False, joining, state)
        if err is not None and err.code == "SYNC_AUTH":
            with self.suspend():
                print("\n" + TX.SYNC_PASSPHRASE + "\n")
                rep, err = self.sync_core(True, joining, state)
        return rep, err

    @work
    async def action_sync(self):
        """s: set up sync (first time) or the sync menu."""
        if not self.sync_state:
            res = await self.push_screen_wait(SyncSetup())
            if not res:
                return
            entropy = res["entropy"] if res["mode"] == "join" else sync.new_entropy()
            state = {"way": "git", "remote": res["remote"], "branch": res["branch"], "entropy": entropy.hex()}
            rep, err = await self.sync_now(joining=res["mode"] == "join", state=state)
            if err:                                   # nothing saved: no half-set-up sync
                self.after_sync(None, err, False); return
            self.sync_state = state
            self.after_sync(rep, None, False)
            if res["mode"] == "new":
                await self.push_screen_wait(WordsView(sync.to_words(entropy)))
            return
        last = self.sync_state.get("last_sync")
        info = TX.SYNC_MENU_INFO.format(remote=f'{self.sync_state.get("remote", "?")}  ({self.sync_state.get("branch", "main")})',
                                        last=time.strftime("%d.%m. %H:%M", time.localtime(last)) if last else "–")
        if self.sync_err:
            info += f"\n[red]{self.sync_err}[/]"
        what = await self.push_screen_wait(SyncMenu(info))
        if what == "now":
            rep, err = await self.sync_now()
            self.after_sync(rep, err, False)
        elif what == "words" and await self.push_screen_wait(Confirm(TX.SYNC_SHOW_WORDS_ASK)):
            await self.push_screen_wait(WordsView(sync.to_words(bytes.fromhex(self.sync_state["entropy"]))))
        elif what == "leave" and await self.push_screen_wait(Confirm(TX.SYNC_LEAVE_ASK)):
            path = sync._state_path()
            os.replace(path, path + ".left")          # kept, not deleted (rename back = join again without typing)
            self.sync_state, self.sync_msg, self.sync_err = {}, "", ""
            self.render_header(); self.notify(TX.SYNC_LEFT, timeout=6)

    @work
    async def action_operator(self):
        user = os.environ.get("USER", "")
        if await self.push_screen_wait(Confirm(TX.OPERATOR_ASK.format(user=user),
                                               f"sudo {TS} set --operator={user}")):
            with self.suspend():
                subprocess.run(["sudo", TS, "set", f"--operator={user}"])
            self.notify(TX.OPERATOR_DONE, timeout=6)

    @work
    async def action_netcheck(self):
        self.notify(TX.NETCHECK_RUN, timeout=3)
        rc, out = run([TS, "netcheck"], timeout=40)
        body = Text()
        for l in out.splitlines():
            body.append(l + "\n", style="green" if "true" in l else "red" if "false" in l else "")
        body.append("\n" + TX.NETCHECK_HELP, style="dim")
        await self.push_screen_wait(TextView(TX.NETCHECK_TITLE, body))

    @work
    async def action_ping(self):
        if not self.selected_ip:
            self.notify(TX.PING_SELECT, severity="warning"); return
        self.notify(TX.PING_RUN.format(ip=self.selected_ip), timeout=3)
        rc, out = run([TS, "ping", "-c", "4", self.selected_ip], timeout=30)
        body = Text(out + "\n\n", style="" if rc == 0 else "red")
        body.append(TX.PING_HELP, style="dim")
        await self.push_screen_wait(TextView(f"tailscale ping {self.selected_ip}", body))

    @work
    async def action_logs(self):
        rc, out = run(["journalctl", "-u", "tailscaled", "-n", "300", "--no-pager"])
        await self.push_screen_wait(TextView("journalctl -u tailscaled", out or TX.LOG_EMPTY))

    @work
    async def action_help(self):
        await self.push_screen_wait(TextView(TX.HELP_TITLE.format(v=VERSION), Text.from_markup(TX.HELP.format(s=SAFETY_WAIT_S))))

def cli(argv: list[str]) -> int | None:
    """Command line besides the window. None = start the window.
    --version  print the version (packages and CI use it)
    --setup    the per-user part: sudo rule per VPN in your list, Tailscale without sudo. In a system
               package (/usr/…) that is install.sh --system (no private Python, no launcher – the package has them)."""
    if "--version" in argv:
        print(f"MazeWalker {VERSION}"); return 0
    if "--setup" in argv:
        here = os.path.dirname(os.path.realpath(__file__))
        mode = ["--system"] if here.startswith("/usr/") else []
        return subprocess.call(["bash", os.path.join(here, "install.sh"), *mode])
    return None

if __name__ == "__main__":
    rc = cli(sys.argv[1:])
    if rc is None:
        MazeWalker().run()
    else:
        sys.exit(rc)
