"""diagnose.py – every check with fakes: no network, no ip/ping/getent, no WireGuard."""
import os, struct, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MAZEWALKER_LANG", "en")
import diagnose as D

# `ip -j route show table main` on a laptop in a café (192.168.1.0/24) with a WireGuard "office" up
ROUTES = ('[{"dst":"default","gateway":"192.168.1.1","dev":"wlan0","protocol":"dhcp","metric":600,"flags":[]},'
          '{"dst":"192.168.1.0/24","dev":"wlan0","protocol":"kernel","scope":"link","prefsrc":"192.168.1.23","flags":[]},'
          '{"dst":"169.254.0.0/16","dev":"wlan0","scope":"link","flags":[]},'
          '{"dst":"10.9.0.0/24","dev":"office","protocol":"kernel","scope":"link","flags":[]}]')


def probe(cmds=None, ping=True, tcp=True, dns=0):
    """Fake probe. cmds = {first-args-tuple: (rc, out)} matched by prefix; records every call."""
    calls = []
    def run(args, timeout=0):
        calls.append(args)
        for k, v in (cmds or {}).items():
            if tuple(args[:len(k)]) == k:
                return v(args) if callable(v) else v
        return 1, ""
    pr = D.Probe(run=run, ping=lambda h: ping(h) if callable(ping) else ping,
                 tcp=lambda h, p: tcp, dns=lambda s: dns(s) if callable(dns) else dns)
    pr.calls = calls
    return pr

IP = ("ip", "-j", "route")


class Parsing(unittest.TestCase):
    def test_routes(self):
        gw, nets = D.parse_routes(ROUTES, ["office"])
        self.assertEqual(gw, "192.168.1.1")
        self.assertEqual(nets, ["192.168.1.0/24"])                 # link-local and the VPN itself skipped
        self.assertEqual(D.parse_routes("not json", []), ("", []))

    def test_hosts(self):
        self.assertEqual(D.target_host("NAS=10.0.0.5:445"), "10.0.0.5")
        self.assertEqual(D.target_host("gw=192.168.6.1"), "192.168.6.1")
        self.assertEqual(D.endpoint_host("vpn.example.org:51820"), "vpn.example.org")
        self.assertEqual(D.endpoint_host("[2001:db8::1]:51820"), "2001:db8::1")

    def test_dns_reply(self):
        reply = struct.pack(">HHHHHH", 77, 0x8185, 1, 0, 0, 0)     # QR set, rcode 5 = REFUSED
        self.assertEqual(D.parse_dns_reply(reply, 77), 5)
        self.assertIsNone(D.parse_dns_reply(reply, 78))              # not our question
        self.assertIsNone(D.parse_dns_reply(struct.pack(">HHHHHH", 77, 0x0100, 1, 0, 0, 0), 77))   # a query, not a reply
        self.assertIsNone(D.parse_dns_reply(b"\x00", 77))

    def test_clash(self):
        lan = ["192.168.1.0/24"]
        self.assertEqual(D.clashes(lan, ["192.168.1.0/24"], [], False), lan)           # same range → clash
        self.assertEqual(D.clashes(lan, ["192.168.0.0/16"], [], False), lan)           # wider VPN range → local part hidden
        self.assertEqual(D.clashes(lan, ["192.168.1.10/32"], [], False), [])           # exact route beats it → fine
        self.assertEqual(D.clashes(lan, ["10.0.0.0/8"], [], False), [])
        self.assertEqual(D.clashes(lan, ["0.0.0.0/0"], ["192.168.1.10"], True), lan)   # full tunnel: target is local
        self.assertEqual(D.clashes(lan, ["0.0.0.0/0"], ["10.0.0.5"], True), [])
        self.assertEqual(D.clash_fix_hosts("192.168.1.0/24", ["192.168.1.10", "10.0.0.5", "nas.lan"]), ["192.168.1.10/32"])

    def test_data_flow(self):
        self.assertEqual(D.data_flow(None, (5, 5)), "first")
        self.assertEqual(D.data_flow((100, 100), (100, 100 + D.DATA_MIN_TX_BYTES)), "out_only")
        self.assertEqual(D.data_flow((100, 100), (100, 164)), "quiet")                 # two keepalives – not flagged
        self.assertEqual(D.data_flow((100, 100), (200, 9000)), "ok")
        self.assertEqual(D.data_flow((900, 900), (10, 10)), "first")                   # counters reset

    def test_stall_pattern(self):
        case_0712 = [19, 21, 18, 6000, 4200, 2100, 20, 19, 22, 18, 25, 3000, 19, 20, 21, 18]   # field case 07.12.2026
        self.assertEqual(D.stall_pattern(case_0712, 20), "stalls")
        self.assertEqual(D.stall_pattern([20.0] * 20, 20), "ok")
        self.assertEqual(D.stall_pattern([700, 750, 1100, 720] * 5, 20), "ok")         # slow but steady (satellite) ≠ stall
        self.assertEqual(D.stall_pattern([20.0] * 10, 20), "loss")
        self.assertEqual(D.stall_pattern([], 20), "dead")
        self.assertEqual(D.ping_times("64 bytes from 1.1.1.1: icmp_seq=1 ttl=57 time=19.3 ms\n… time<1 ms"), [19.3, 1.0])

    def test_mtu_search(self):
        tried = []
        fits = lambda n: tried.append(n) or n <= 1372
        self.assertEqual(D.mtu_search(fits, 1280, 1420), 1372)
        self.assertLess(len(tried), 12)                                                 # binary search, not 140 pings
        self.assertEqual(D.mtu_search(lambda n: True, 1280, 1420), 1420)
        self.assertIsNone(D.mtu_search(lambda n: False, 1280, 1420))

    def test_first_problem(self):
        rows = [("fail", "Server answers?  NEVER", "", ""), ("ok", "router", "", "", True),
                ("fail", "Internet without the VPN does NOT work", "", "", True), ("info", "x", "", "")]
        self.assertEqual(D.first_problem(rows), (1, "Server answers?  NEVER", "Internet without the VPN does NOT work"))
        self.assertEqual(D.first_problem([("ok", "a", "", ""), ("fail", "sub", "", "", True), ("fail", "b", "", "")]), (2, "b", ""))
        self.assertIsNone(D.first_problem([("ok", "a", "", "")]))


class Rows(unittest.TestCase):
    def test_local_rows(self):
        r = D.local_rows(probe({IP: (0, ROUTES)}), ["office"], "1.1.1.1:443", False)
        self.assertEqual([x[0] for x in r], ["ok", "ok"])
        self.assertIn("192.168.1.1", r[0][1]); self.assertIn("the problem is the VPN", r[1][1])
        r = D.local_rows(probe({IP: (0, ROUTES)}, tcp=False), ["office"], "1.1.1.1:443", False)
        self.assertEqual(r[1][0], "fail"); self.assertIn("not the VPN", r[1][1])
        r = D.local_rows(probe({IP: (0, ROUTES)}, ping=False), ["office"], "1.1.1.1:443", True)
        self.assertEqual([x[0] for x in r], ["warn", "info"])                          # full tunnel on: internet not testable
        r = D.local_rows(probe({IP: (0, "[]")}), [], "1.1.1.1:443", False)
        self.assertEqual(r[0][0], "fail"); self.assertEqual(len(r), 1)                 # no way out at all

    def test_endpoint_rows(self):
        pr = probe({("getent",): lambda a: (0, "203.0.113.7  STREAM vpn.example.org") if a[2] == "vpn.example.org" else (2, "")})
        r = D.endpoint_rows(pr, ["vpn.example.org:51820", "gone.example.org:51820", "198.51.100.1:51820"])
        self.assertEqual([x[0] for x in r], ["ok", "fail"])                            # a number needs no lookup
        self.assertIn("203.0.113.7", r[0][1])
        self.assertEqual(D.endpoint_rows(pr, None)[0][0], "info")                      # profile from before 0.6

    def test_dns_rows(self):
        r = D.dns_rows(probe(dns=lambda s: {"10.9.0.1": 0, "10.9.0.2": None, "10.9.0.3": 5}[s]), ["10.9.0.1", "10.9.0.2", "10.9.0.3"])
        self.assertEqual([x[0] for x in r], ["ok", "fail", "warn"])

    def test_clash_rows(self):
        p = {"networks": ["192.168.1.0/24"], "checks": ["NAS=192.168.1.10:445"], "full_tunnel": False}
        r = D.clash_rows(probe({IP: (0, ROUTES)}), ["office"], p, on=True)
        self.assertEqual(r[0][0], "fail"); self.assertIn("192.168.1.10/32", r[0][3])   # exact fix offered
        self.assertEqual(D.clash_rows(probe({IP: (0, ROUTES)}), ["office"], p, on=False)[0][0], "warn")
        self.assertEqual(D.clash_rows(probe({IP: (0, ROUTES)}), ["office"], dict(p, networks=["10.0.0.0/8"], checks=[]), on=True), [])

    def test_mtu_rows(self):
        pr = probe({("ping",): lambda a: (0 if int(a[a.index("-s") + 1]) + 28 <= 1372 else 1, "")})
        r = D.mtu_rows(pr, "10.9.0.1", 1420)
        self.assertEqual(r[0][0], "warn"); self.assertIn("1372", r[0][1]); self.assertIn("MTU = 1372", r[0][3])
        self.assertTrue(all("-M" in c and "do" in c for c in pr.calls))               # never fragment, or the test lies
        self.assertEqual(D.mtu_rows(probe({("ping",): (0, "")}), "10.9.0.1", 1420)[0][0], "ok")
        self.assertEqual(D.mtu_rows(probe(), "10.9.0.1", 1420)[0][0], "info")         # target doesn't answer ping
        self.assertEqual(D.mtu_rows(probe(), "", 1420)[0][0], "info")

    def test_stall_rows(self):
        out = "\n".join(f"64 bytes from 10.9.0.1: icmp_seq={n} ttl=64 time={t} ms" for n, t in enumerate([19, 6000, 20, 21, 4000, 18] * 3))
        r = D.stall_rows(probe({("ping",): (0, out)}), "10.9.0.1")
        self.assertEqual(r[0][0], "fail"); self.assertIn("one config per device", r[0][3])
        self.assertEqual(D.stall_rows(probe({("ping",): (1, "")}), "10.9.0.1")[0][0], "fail")

    def test_deep_target(self):
        self.assertEqual(D.deep_target({"checks": ["NAS=10.0.0.5:445"], "dns": ["10.9.0.1"]}, "x"), "10.0.0.5")
        self.assertEqual(D.deep_target({"dns": ["10.9.0.1"]}, "x"), "10.9.0.1")
        self.assertEqual(D.deep_target({}, "1.1.1.1"), "1.1.1.1")


if __name__ == "__main__":
    unittest.main()
