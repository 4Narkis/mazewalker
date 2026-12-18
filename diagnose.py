"""diagnose.py – the "why?" behind a failed step (MazeWalker 0.6 deeper diagnosis).

Does:      small checks that explain a problem: local network, internet without the VPN, server name,
           data both ways, DNS inside the tunnel, address clash, MTU probe, stall pattern.
           Every check returns plain rows (state, title, detail, fix) – texts come from texts.py.
Does NOT:  switch anything, write files, need root. Never guesses: no facts → no row.
Called by: mazewalker.py (wg_steps, deep test 't') and tests/test_diagnose.py.
How to test: every command goes through a Probe (run/ping/tcp), so tests hand in fakes.

Contents:  1 change here · 2 probe · 3 parsing (pure) · 4 checks that build rows · 5 deep test
"""
from __future__ import annotations

import ipaddress, json, random, re, socket, statistics, struct
from dataclasses import dataclass
from typing import Callable

import texts as TX

# ╔══════════════════════════════════════════════════════════════════╗
# ║  CHANGE HERE – nothing else in this file                         ║
# ╚══════════════════════════════════════════════════════════════════╝
DNS_PORT = 53
DNS_TIMEOUT_S = 2.0          # per DNS server. A working resolver answers in well under 1 s.
# "Data goes out, nothing comes back": only said when at least this much left the device between
# two checks and NOT ONE byte came back. Idle tunnels send keepalives (32 B each, every ~25 s) and
# rekey every 2 min (148 B out / 92 B back) – far below this, so a quiet tunnel is never flagged.
DATA_MIN_TX_BYTES = 4096
# MTU probe: search between these inner packet sizes. 1280 = IPv6 minimum (RFC 8200) – below that
# the VPN can't carry IPv6 at all, so it's the lowest value worth suggesting.
MTU_PROBE_MIN = 1280
PING_OVERHEAD_V4 = 28        # 20 B IPv4 header + 8 B ICMP header  (ping -s = payload only)
PING_OVERHEAD_V6 = 48        # 40 B IPv6 header + 8 B ICMPv6 header
MTU_PINGS_PER_SIZE = 2       # one lost ping must not count as "too big"
# Stall pattern (field case 07.12.2026: same key on home PC + laptop → 19 ms … 6 s, replies in bunches)
STALL_PINGS = 20             # pings sent for the pattern test (~10 s with the interval below)
STALL_INTERVAL_S = 0.5
STALL_RTT_MS = 1000          # a reply slower than this counts as a stall …
STALL_FACTOR = 10            # … when it's also ≥ 10 × the median (a slow but steady link is not a stall)
LOSS_WARN_PCT = 20           # more lost than this = "loses packets"
# ════════════════════════════════════════════════════════════════════

Row = tuple   # (state "ok"/"warn"/"fail"/"info", title, detail, fix[, sub-row flag])


# ═════ 2. probe – the only place that touches the system ═════
@dataclass
class Probe:
    """Commands used by the checks. mazewalker.py hands in its own run/ping/tcp; tests hand in fakes."""
    run: Callable[..., tuple[int, str]]                 # run(args, timeout=…) → (exit code, output)
    ping: Callable[[str], bool]                         # one ping, True = answer
    tcp: Callable[[str, int], bool]                     # TCP connect, True = open
    dns: Callable[[str], int | None] | None = None      # DNS query → rcode, None = no answer (default: dns_rcode)

    def dns_rcode(self, server: str) -> int | None:
        return (self.dns or dns_rcode)(server)


def dns_rcode(server: str, timeout: float = DNS_TIMEOUT_S) -> int | None:
    """Ask the DNS server for the root name servers ('.' NS). Any resolver answers that, even one that only
    knows private names (it then says REFUSED – still an answer). Returns the reply code, None = no reply."""
    qid = random.randint(0, 0xFFFF)
    packet = struct.pack(">HHHHHH", qid, 0x0100, 1, 0, 0, 0) + b"\x00" + struct.pack(">HH", 2, 1)  # RD, 1 question, ". NS IN"
    fam = socket.AF_INET6 if ":" in server else socket.AF_INET
    try:
        with socket.socket(fam, socket.SOCK_DGRAM) as s:
            s.settimeout(timeout)
            s.connect((server, DNS_PORT))
            s.send(packet)
            reply = s.recv(512)
    except OSError:
        return None
    return parse_dns_reply(reply, qid)


# ═════ 3. parsing – pure functions, no system access ═════
def parse_dns_reply(reply: bytes, qid: int) -> int | None:
    """Reply code (0 = OK, 2 = SERVFAIL, 5 = REFUSED …) if this is the answer to our question, else None."""
    if len(reply) < 12:
        return None
    rid, flags = struct.unpack(">HH", reply[:4])
    if rid != qid or not flags & 0x8000:      # wrong id or not a reply
        return None
    return flags & 0x000F


def parse_routes(route_json: str, skip_devs: list[str]) -> tuple[str, list[str]]:
    """`ip -j route show table main` → (default gateway or "", local networks).
    Local network = a route the kernel made for a network card ("scope link"), not one of the VPNs."""
    try:
        routes = json.loads(route_json or "[]")
    except json.JSONDecodeError:
        return "", []
    gw, nets = "", []
    for r in routes if isinstance(routes, list) else []:
        dev, dst = r.get("dev", ""), r.get("dst", "")
        if dev in skip_devs:
            continue
        if dst == "default" and r.get("gateway") and not gw:
            gw = r["gateway"]
        elif r.get("scope") == "link" and dst != "default":
            try:
                net = ipaddress.ip_network(dst, strict=False)
            except ValueError:
                continue
            if not net.is_link_local and str(net) not in nets:
                nets.append(str(net))
    return gw, nets


def target_host(check: str) -> str:
    """'NAS=10.0.0.5:445' → '10.0.0.5' · 'gw=192.168.6.1' → '192.168.6.1'."""
    hp = check.split("=", 1)[-1]
    host, sep, port = hp.rpartition(":")
    return host if sep and port.isdigit() else hp


def endpoint_host(endpoint: str) -> str:
    """'vpn.example.org:51820' → 'vpn.example.org' · '[2001:db8::1]:51820' → '2001:db8::1'."""
    e = endpoint.strip()
    if e.startswith("["):
        return e[1:e.find("]")] if "]" in e else e
    return e.rpartition(":")[0] if ":" in e else e


def is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def clashes(lan_nets: list[str], vpn_nets: list[str], targets: list[str], full: bool) -> list[str]:
    """Local networks that hide parts of the VPN. A VPN route that is MORE specific than the local
    network wins (e.g. 192.168.1.10/32 beats the café's 192.168.1.0/24), so it's not a clash.
    Full tunnel: wg-quick lets local routes win (suppress_prefixlength 0) → only targets can clash."""
    out = []
    lans = [ipaddress.ip_network(n, strict=False) for n in lan_nets]
    hosts = [ipaddress.ip_network(h) for h in targets if is_ip(h)]
    nets = []
    for n in vpn_nets:
        try:
            nets.append(ipaddress.ip_network(n, strict=False))
        except ValueError:
            pass
    for lan in lans:
        if full:      # no VPN route beats the local one → any target inside it is reached locally
            hit = any(h.version == lan.version and h.subnet_of(lan) for h in hosts)
        else:         # VPN route as wide as (or wider than) the local network → the local one wins / wg-quick fails
            hit = any(v.version == lan.version and v.overlaps(lan) and v.prefixlen <= lan.prefixlen for v in nets)
        if hit and str(lan) not in out:
            out.append(str(lan))
    return out


def clash_fix_hosts(lan: str, targets: list[str]) -> list[str]:
    """Targets inside the clashing local network → the exact /32 (/128) routes that would fix them."""
    net = ipaddress.ip_network(lan, strict=False)
    return [str(ipaddress.ip_network(h)) for h in targets if is_ip(h) and ipaddress.ip_address(h) in net]


def data_flow(prev: tuple[int, int] | None, now: tuple[int, int]) -> str:
    """Byte counters (rx, tx) at the last check and now → 'ok' / 'out_only' / 'quiet' / 'first'."""
    if prev is None:
        return "first"
    drx, dtx = now[0] - prev[0], now[1] - prev[1]
    if drx < 0 or dtx < 0:
        return "first"                        # counters reset (VPN was off/on in between)
    if dtx >= DATA_MIN_TX_BYTES and drx == 0:
        return "out_only"
    return "ok" if drx > 0 else "quiet"


def ping_times(out: str) -> list[float]:
    """Reply times in ms from ping output ('… time=19.3 ms')."""
    return [float(m) for m in re.findall(r"time[=<]([\d.]+)\s*ms", out)]


def stall_pattern(times_ms: list[float], sent: int) -> str:
    """'dead' (nothing back) / 'stalls' / 'loss' / 'ok'. Stalls = some replies take seconds while most are fast."""
    if not times_ms:
        return "dead"
    med = statistics.median(times_ms)
    if max(times_ms) >= STALL_RTT_MS and max(times_ms) >= STALL_FACTOR * max(med, 1.0):
        return "stalls"
    if (sent - len(times_ms)) * 100 / max(sent, 1) > LOSS_WARN_PCT:
        return "loss"
    return "ok"


def mtu_search(fits: Callable[[int], bool], lo: int, hi: int) -> int | None:
    """Largest packet size in [lo, hi] that gets through (binary search, ~8 probes for 1280…1420).
    None = not even lo gets through."""
    if hi < lo or not fits(lo):
        return None
    if fits(hi):
        return hi
    good, bad = lo, hi
    while bad - good > 1:
        mid = (good + bad) // 2
        if fits(mid):
            good = mid
        else:
            bad = mid
    return good


# ═════ 4. checks that build rows ═════
def local_rows(probe: Probe, skip_devs: list[str], internet_test: str, full_tunnel_on: bool) -> list[Row]:
    """Is it the VPN at all? Local network (router) → internet without the VPN.
    With a full tunnel ON the internet can't be tested around it (all traffic goes into the tunnel)."""
    rows: list[Row] = []
    rc, out = probe.run(["ip", "-j", "route", "show", "table", "main"], timeout=5)
    gw, _ = parse_routes(out if rc == 0 else "", skip_devs)
    if not gw:
        rows.append(("fail", TX.WHY_NO_ROUTER, "", TX.WHY_NO_ROUTER_FIX))
        return rows
    if probe.ping(gw):
        rows.append(("ok", TX.WHY_ROUTER_OK.format(gw=gw), "", ""))
    else:
        rows.append(("warn", TX.WHY_ROUTER_SILENT.format(gw=gw), TX.WHY_ROUTER_SILENT_DETAIL, ""))
    if full_tunnel_on:
        rows.append(("info", TX.WHY_NET_UNTESTABLE, "", ""))
        return rows
    host, _, port = internet_test.rpartition(":")
    if probe.tcp(host, int(port)):
        rows.append(("ok", TX.WHY_NET_OK, "", ""))
    else:
        rows.append(("fail", TX.WHY_NET_FAIL, "", TX.WHY_NET_FAIL_FIX))
    return rows


def endpoint_rows(probe: Probe, endpoints: list[str] | None) -> list[Row]:
    """Server name resolves? Only for names – a server given as a number needs no lookup."""
    if endpoints is None:
        return [("info", TX.WHY_EP_UNKNOWN, "", TX.WHY_EP_UNKNOWN_FIX)]
    rows: list[Row] = []
    for ep in endpoints:
        host = endpoint_host(ep)
        if not host or is_ip(host):
            continue
        rc, out = probe.run(["getent", "ahosts", host], timeout=5)
        addr = out.split()[0] if rc == 0 and out.split() else ""
        rows.append(("ok", TX.WHY_EP_OK.format(host=host, ip=addr), "", "") if addr
                    else ("fail", TX.WHY_EP_FAIL.format(host=host), "", TX.WHY_EP_FAIL_FIX))
    return rows


def data_row(state: str, drx: int, dtx: int) -> Row | None:
    """Step 'data both ways'. None on the very first check (nothing to compare yet)."""
    if state == "first":
        return None
    if state == "out_only":
        return ("warn", TX.DATA_OUT_ONLY, TX.DATA_DETAIL.format(rx=drx, tx=dtx), TX.DATA_OUT_ONLY_FIX)
    if state == "quiet":
        return ("info", TX.DATA_QUIET, "", "")
    return ("ok", TX.DATA_OK, TX.DATA_DETAIL.format(rx=drx, tx=dtx), "")


def dns_rows(probe: Probe, servers: list[str]) -> list[Row]:
    """DNS servers from the config: do they answer? A dead one makes every name lookup wait."""
    rows: list[Row] = []
    for s in servers:
        rc = probe.dns_rcode(s)
        if rc is None:
            rows.append(("fail", TX.DNS_SILENT.format(ip=s), TX.DNS_SILENT_DETAIL, TX.DNS_SILENT_FIX))
        elif rc == 5:
            rows.append(("warn", TX.DNS_REFUSED.format(ip=s), "", TX.DNS_REFUSED_FIX))
        else:
            rows.append(("ok", TX.DNS_OK.format(ip=s), "", ""))
    return rows


def clash_rows(probe: Probe, skip_devs: list[str], p: dict, on: bool) -> list[Row]:
    """Address clash: local Wi-Fi uses the same range as the VPN (café / hotel case). Row only if found."""
    rc, out = probe.run(["ip", "-j", "route", "show", "table", "main"], timeout=5)
    _, lans = parse_routes(out if rc == 0 else "", skip_devs)
    targets = [target_host(c) for c in p.get("checks") or []]
    rows: list[Row] = []
    for lan in clashes(lans, p.get("networks") or [], targets, bool(p.get("full_tunnel"))):
        fixes = clash_fix_hosts(lan, targets)
        fix = (TX.CLASH_FIX_HOSTS.format(nets=", ".join(fixes)) if fixes and not p.get("full_tunnel")
               else TX.CLASH_FIX_FULL if p.get("full_tunnel") else TX.CLASH_FIX)
        rows.append(("fail" if on else "warn", TX.CLASH.format(lan=lan), TX.CLASH_DETAIL, fix))
    return rows


# ═════ 5. deep test (key t) – slow, only on request ═════
def iface_mtu(iface: str) -> int | None:
    try:
        return int(open(f"/sys/class/net/{iface}/mtu").read())
    except (OSError, ValueError):
        return None


def mtu_rows(probe: Probe, target: str, mtu: int | None) -> list[Row]:
    """Find the biggest packet that gets through the tunnel to target. Bigger than that = lost silently."""
    if not target or not mtu:
        return [("info", TX.MTU_NO_TARGET, "", "")]
    over = PING_OVERHEAD_V6 if ":" in target else PING_OVERHEAD_V4
    def fits(size: int) -> bool:
        rc, _ = probe.run(["ping", "-c", str(MTU_PINGS_PER_SIZE), "-i", "0.2", "-W", "1", "-M", "do",
                           "-s", str(size - over), target], timeout=MTU_PINGS_PER_SIZE + 4)
        return rc == 0
    lo = min(MTU_PROBE_MIN, mtu)
    best = mtu_search(fits, lo, mtu)
    if best is None:
        return [("info", TX.MTU_NO_ANSWER.format(t=target), "", TX.MTU_NO_ANSWER_FIX)]
    if best >= mtu:
        return [("ok", TX.MTU_OK.format(mtu=mtu, t=target), "", "")]
    return [("warn", TX.MTU_SMALL.format(best=best, mtu=mtu), "", TX.MTU_SMALL_FIX.format(best=best))]


def stall_rows(probe: Probe, target: str) -> list[Row]:
    """Ping STALL_PINGS times and look at the pattern. A hint, not a proof – Wi-Fi can look similar."""
    if not target:
        return [("info", TX.MTU_NO_TARGET, "", "")]
    deadline = int(STALL_PINGS * STALL_INTERVAL_S) + 8      # late replies (seconds) still count
    _, out = probe.run(["ping", "-c", str(STALL_PINGS), "-i", str(STALL_INTERVAL_S), "-w", str(deadline), target],
                       timeout=deadline + 3)
    t = ping_times(out)
    kind = stall_pattern(t, STALL_PINGS)
    stats = TX.STALL_STATS.format(n=len(t), sent=STALL_PINGS, lo=min(t) if t else 0, med=statistics.median(t) if t else 0, hi=max(t) if t else 0)
    return [{"ok": ("ok", TX.STALL_OK, stats, ""),
             "stalls": ("fail", TX.STALL_FOUND, stats, TX.STALL_FIX),
             "loss": ("warn", TX.STALL_LOSS, stats, TX.STALL_LOSS_FIX),
             "dead": ("fail", TX.STALL_DEAD.format(t=target), "", TX.MTU_NO_ANSWER_FIX)}[kind]]


def deep_target(p: dict, fallback: str) -> str:
    """Where to send test pings: your first target, else the config's DNS server, else fallback (knock target)."""
    for c in p.get("checks") or []:
        return target_host(c)
    for d in p.get("dns") or []:
        return d
    return fallback


# ═════ 6. reading the rows ═════
def is_sub(row: Row) -> bool:
    """Sub-rows (the "why?" lines under a step) have no number and never count as 'the problem'."""
    return len(row) > 4 and bool(row[4])


def first_problem(rows: list[Row]) -> tuple[int, str, str] | None:
    """(step number, title, cause) of the first ✗. cause = title of the first failed "why?" line under it."""
    n = 0; found = None
    for r in rows:
        if is_sub(r):
            if found and r[0] == "fail" and not found[2]:
                found = (found[0], found[1], r[1])
            continue
        if found:
            break
        n += 1
        if r[0] == "fail":
            found = (n, r[1], "")
    return found


# ═════ 7. checks across VPNs (0.8.3, field case 18.12.2026) ═════
def route_dev(route_json: str) -> str:
    """`ip -j route get <ip>` → the interface the packet would leave on ('' = unknown)."""
    try:
        r = json.loads(route_json or "[]")
        return (r[0].get("dev") or "") if isinstance(r, list) and r else ""
    except (json.JSONDecodeError, AttributeError):
        return ""


def route_rows(probe: Probe, endpoints: list[str] | None, own: str, vpns: dict[str, str]) -> list[Row]:
    """Is the server reached through ANOTHER VPN? A full tunnel that is on carries everything – also this
    VPN's handshake, which then arrives at the server from inside a tunnel and usually gets no answer.
    vpns = {interface: name} of the other VPNs. Only a found case gives a row."""
    rows: list[Row] = []
    for ep in endpoints or []:
        host = endpoint_host(ep)
        ip = host if is_ip(host) else ""
        if not ip and host:
            rc, out = probe.run(["getent", "ahosts", host], timeout=5)
            ip = out.split()[0] if rc == 0 and out.split() else ""
        if not ip:
            continue
        rc, out = probe.run(["ip", "-j", "route", "get", ip], timeout=5)
        dev = route_dev(out) if rc == 0 else ""
        if dev and dev != own and dev in vpns:
            rows.append(("fail", TX.VIA_OTHER_VPN.format(name=vpns[dev]), TX.VIA_OTHER_VPN_DETAIL.format(ip=ip, dev=dev),
                         TX.VIA_OTHER_VPN_FIX.format(name=vpns[dev])))
    return rows


def _ep_key(ep: str) -> str:
    return ep.strip().lower()


def sibling_rows(p: dict, others: list[dict], up: set[str]) -> list[Row]:
    """Another VPN in the list goes to the SAME server (usually another device's config – one config per
    device, or both stall), or is on and carries the same network (only one of them gets the traffic)."""
    rows: list[Row] = []
    mine_ep = {_ep_key(e) for e in p.get("endpoints") or []}
    mine_nets = []
    for n in p.get("networks") or []:
        try:
            mine_nets.append(ipaddress.ip_network(n, strict=False))
        except ValueError:
            pass
    for o in others:
        if o.get("interface") == p.get("interface"):
            continue
        name = o.get("name") or o.get("interface")
        if mine_ep & {_ep_key(e) for e in o.get("endpoints") or []}:
            rows.append(("warn", TX.SAME_SERVER.format(name=name), "", TX.SAME_SERVER_FIX))
        elif o.get("interface") in up and p.get("interface") in up:
            shared = []
            for n in o.get("networks") or []:
                try:
                    on = ipaddress.ip_network(n, strict=False)
                except ValueError:
                    continue
                if on.prefixlen > 0 and any(on.version == m.version and on.overlaps(m) and m.prefixlen > 0 for m in mine_nets):
                    shared.append(str(on))
            if shared:
                rows.append(("warn", TX.SAME_NETS.format(name=name, nets=", ".join(shared)), "", TX.SAME_NETS_FIX.format(name=name)))
    return rows
