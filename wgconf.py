"""wgconf.py – reads a WireGuard .conf (wg-quick format) and says what it would do.

Does:      find root commands (PreUp/PostUp/PreDown/PostDown), find full tunnel, check the
           interface name, give back a cleaned copy without the root commands.
Does NOT:  write to /etc, run anything, show or log the private key.
Called by: mazewalker.py (add-VPN screen) and tests/test_wgconf.py.
Change here: the allowed interface name pattern (see box below).
"""
from __future__ import annotations

import ipaddress, re
from dataclasses import dataclass, field

# ╔══════════════════════════════════════════════════════════════════╗
# ║  CHANGE HERE – nothing else in this file                         ║
# ╚══════════════════════════════════════════════════════════════════╝
# Interface name = file name in /etc/wireguard without ".conf".
# Linux allows max 15 characters (IFNAMSIZ 16 incl. end byte).
# We allow fewer characters than wg-quick does (no "=" or "+"), because the name
# also goes into a sudoers rule, where "=" would need escaping.  Example: "office-wg"
IFACE_MAX_CHARS = 15
IFACE_PATTERN = r"[A-Za-z0-9_.-]+"
# Lines that wg-quick runs AS ROOT when the VPN goes on/off (wg-quick(8)).
HOOK_KEYS = ("preup", "postup", "predown", "postdown")
# AllowedIPs entries that mean "send ALL internet traffic through the tunnel".
FULL_TUNNEL_NETS = ("0.0.0.0/0", "::/0")
# MTU range accepted in the edit form. 1420 = WireGuard's usual value; 1280 = safe for bad networks
# (IPv6 minimum, RFC 8200). Below 576 IPv4 itself breaks (RFC 791).
MTU_MIN, MTU_MAX = 576, 9000
# ════════════════════════════════════════════════════════════════════


@dataclass
class ConfInfo:
    ok: bool                                  # False = not a usable WireGuard config
    error: str = ""                           # short code, see texts.py ("CONF_…")
    hooks: list[str] = field(default_factory=list)   # the root command lines, as written
    full_tunnel: bool = False
    endpoints: list[str] = field(default_factory=list)
    allowed_ips: list[str] = field(default_factory=list)
    has_dns: bool = False
    dns: list[str] = field(default_factory=list)      # DNS server addresses (not search domains)
    public_key: str = ""                      # THIS device's public key (not secret) – what the server must know; "" = unknown


def public_key(private_b64: str) -> str:
    """WireGuard public key from the private key (X25519, base64) – the same as `wg pubkey`.
    The public key is what the server lists for this device; comparing it is how you see whether the
    server knows this config (field 18.12.2026: client not active on the server). "" if not computable."""
    try:
        import base64
        from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        raw = base64.b64decode(private_b64.strip(), validate=True)
        pub = X25519PrivateKey.from_private_bytes(raw).public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        return base64.b64encode(pub).decode()
    except Exception:                         # no cryptography, broken key – just unknown, never an error
        return ""


def _key(line: str) -> str:
    """'PostUp = iptables …' → 'postup'. wg-quick compares keys without case."""
    return line.split("=", 1)[0].strip().lower() if "=" in line else ""


def inspect(text: str) -> ConfInfo:
    """Read the config text. Never returns the private key."""
    sections = [l.strip().lower() for l in text.splitlines() if l.strip().startswith("[")]
    if "[interface]" not in sections:
        return ConfInfo(False, "CONF_NO_INTERFACE")
    if "[peer]" not in sections:
        return ConfInfo(False, "CONF_NO_PEER")
    if not any(_key(l) == "privatekey" for l in text.splitlines()):
        return ConfInfo(False, "CONF_NO_KEY")
    info = ConfInfo(True)
    table_off = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        k = _key(line)
        if not k:
            continue
        val = line.split("=", 1)[1].strip()
        if k in HOOK_KEYS:
            info.hooks.append(raw.strip())
        elif k == "allowedips":
            nets = [n.strip() for n in val.split(",") if n.strip()]
            info.allowed_ips += nets
            if any(n in FULL_TUNNEL_NETS for n in nets):
                info.full_tunnel = True
        elif k == "endpoint":
            info.endpoints.append(val)
        elif k == "privatekey":
            info.public_key = public_key(val)     # only the public half is kept
        elif k == "dns":
            info.has_dns = True
            for d in (x.strip() for x in val.split(",")):
                try:
                    info.dns.append(str(ipaddress.ip_address(d)))
                except ValueError:
                    pass                      # a search domain, not a server
        elif k == "table" and val.lower() == "off":
            table_off = True                  # Table = off: wg-quick adds no routes at all
    if table_off:
        info.full_tunnel = False
    return info


def strip_hooks(text: str) -> str:
    """Copy of the config with every root-command line commented out (kept visible, not deleted)."""
    out = []
    for raw in text.splitlines():
        if _key(raw.split("#", 1)[0].strip()) in HOOK_KEYS:
            out.append("# removed by MazeWalker (root command): " + raw.strip())
        else:
            out.append(raw)
    return "\n".join(out) + "\n"


def suggestions(info: ConfInfo) -> list[str]:
    """Targets taken from the config itself (facts, no guessing): its DNS servers."""
    return [f"DNS {n}={ip}" if len(info.dns) > 1 else f"DNS={ip}" for n, ip in enumerate(info.dns, 1)]


def _sections(lines: list[str]) -> list[tuple[str, int, int]]:
    """[(name, start, end)] – start = header line index, end = first line after the section."""
    heads = [(l.strip().lower(), n) for n, l in enumerate(lines) if l.strip().startswith("[")]
    return [(h, n, heads[k + 1][1] if k + 1 < len(heads) else len(lines)) for k, (h, n) in enumerate(heads)]


def settings(text: str) -> dict:
    """What the edit form shows: tunnel networks (only peer), DNS, MTU, number of peers."""
    lines = text.splitlines(); secs = _sections(lines)
    out = {"allowed": [], "dns": "", "mtu": "", "peers": sum(1 for h, *_ in secs if h == "[peer]")}
    for h, a, b in secs:
        for l in lines[a + 1:b]:
            k = _key(l.split("#", 1)[0].strip())
            v = l.split("#", 1)[0].split("=", 1)[1].strip() if k else ""
            if h == "[interface]" and k == "dns": out["dns"] = v
            if h == "[interface]" and k == "mtu": out["mtu"] = v
            if h == "[peer]" and k == "allowedips": out["allowed"] += [x.strip() for x in v.split(",") if x.strip()]
    return out


def _set(lines: list[str], section: str, key: str, value: str) -> list[str]:
    """Set key in the FIRST section with that name; empty value = comment the line out (kept visible)."""
    secs = [s for s in _sections(lines) if s[0] == section]
    if not secs:
        return lines
    _, a, b = secs[0]
    for n in range(a + 1, b):
        if _key(lines[n].split("#", 1)[0].strip()) == key.lower():
            lines[n] = f"{key} = {value}" if value else f"# removed by MazeWalker: {lines[n].strip()}"
            return lines
    if value:
        lines.insert(a + 1, f"{key} = {value}")
    return lines


def check_edits(full: bool, networks: str, dns: str, mtu: str) -> tuple[dict, list[str]]:
    """Form text → (clean values, error codes). Nothing guessed: empty DNS = none, empty MTU = automatic."""
    errs, nets = [], []
    if not full:
        for n in (x.strip() for x in networks.split(",") if x.strip()):
            try:
                nets.append(str(ipaddress.ip_network(n, strict=False)))
            except ValueError:
                errs.append("EDIT_NET")
        if not nets:
            errs.append("EDIT_NO_NET")
    for d in (x.strip() for x in dns.split(",") if x.strip()):
        if " " in d:
            errs.append("EDIT_DNS")
    if mtu.strip() and not (mtu.strip().isdigit() and MTU_MIN <= int(mtu) <= MTU_MAX):
        errs.append("EDIT_MTU")
    allowed = list(FULL_TUNNEL_NETS) if full else nets
    return {"allowed": allowed, "dns": ", ".join(x.strip() for x in dns.split(",") if x.strip()),
            "mtu": mtu.strip()}, sorted(set(errs))


def apply_edits(text: str, allowed: list[str], dns: str, mtu: str) -> str:
    """New config text. Keys, endpoint and everything else stay as they were."""
    lines = text.splitlines()
    lines = _set(lines, "[peer]", "AllowedIPs", ", ".join(allowed))
    lines = _set(lines, "[interface]", "DNS", dns)
    lines = _set(lines, "[interface]", "MTU", mtu)
    return "\n".join(lines) + "\n"


def iface_error(name: str) -> str:
    """'' if the interface name is usable, else a short code."""
    if not name:
        return "IFACE_EMPTY"
    if len(name) > IFACE_MAX_CHARS:
        return "IFACE_TOO_LONG"
    if not re.fullmatch(IFACE_PATTERN, name):
        return "IFACE_CHARS"
    return ""


def iface_from_filename(filename: str) -> str:
    """'Office VPN (Laptop).conf' → 'Office-VPN-Lapt' – a usable suggestion, user can change it."""
    stem = filename.rsplit("/", 1)[-1]
    stem = stem[:-5] if stem.lower().endswith(".conf") else stem
    s = re.sub(r"[^A-Za-z0-9_.-]+", "-", stem).strip("-.") or "wg"
    return s[:IFACE_MAX_CHARS].rstrip("-.")
