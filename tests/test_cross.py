"""0.8.3 – field case 18.12.2026: public key, server reached through another VPN, two VPNs for one server,
networks as targets. Fakes only."""
import base64, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MAZEWALKER_LANG", "en")
import diagnose as D, profiles as P, wgconf as W
try:
    import cryptography  # noqa: F401
    HAVE_CRYPTO = True
except ImportError:
    HAVE_CRYPTO = False

# RFC 7748 §6.1 X25519 test vector (Alice): private scalar → public key. Independent of our code.
ALICE_PRIV = base64.b64encode(bytes.fromhex("77076d0a7318a57d3c16c17251b26645df4c2f87ebc0992ab177fba51db92c2a")).decode()
ALICE_PUB = base64.b64encode(bytes.fromhex("8520f0098930a754748b7ddcb43ef75a0dbf3a0d26381af4eba4a98eaa9b4e6a")).decode()
CONF = f"[Interface]\nPrivateKey = {ALICE_PRIV}\nAddress = 192.168.9.20/32\n[Peer]\nPublicKey = x\nEndpoint = vpn.example.org:51820\nAllowedIPs = 192.168.9.0/24\n"


@unittest.skipUnless(HAVE_CRYPTO, "cryptography not installed")
class PublicKey(unittest.TestCase):
    def test_rfc7748_vector(self):
        self.assertEqual(W.public_key(ALICE_PRIV), ALICE_PUB)
        self.assertEqual(W.public_key("not base64!"), "")
        info = W.inspect(CONF)
        self.assertEqual(info.public_key, ALICE_PUB)
        self.assertNotIn(ALICE_PRIV, repr(info))                        # the private key is never kept


class Targets(unittest.TestCase):
    def test_networks_refused(self):
        good, bad = P.parse_checks("Router=192.168.9.0/24, All=0.0.0.0/24, R0=192.168.9.0, R=192.168.9.1, NAS=10.0.0.5:445, n=nas.lan")
        self.assertEqual(good, ["R=192.168.9.1", "NAS=10.0.0.5:445", "n=nas.lan"])
        self.assertEqual(len(bad), 3)
        self.assertFalse(P.target_is_network("192.168.9.10:80"))
        self.assertTrue(P.target_is_network("192.168.9.0:80"))


def probe(routes):
    """routes = {ip: dev}. getent resolves vpn.example.org → 203.0.113.7."""
    def run(args, timeout=0):
        if args[0] == "getent":
            return (0, "203.0.113.7 STREAM vpn.example.org") if args[2] == "vpn.example.org" else (2, "")
        if args[:4] == ["ip", "-j", "route", "get"]:
            dev = routes.get(args[4])
            return (0, f'[{{"dst":"{args[4]}","dev":"{dev}"}}]') if dev else (2, "")
        return 1, ""
    return D.Probe(run=run, ping=lambda h: True, tcp=lambda h, p: True)


class Cross(unittest.TestCase):
    def test_route_through_other_vpn(self):
        vpns = {"handy": "DN-Handy", "tailscale0": "Home VPN"}
        r = D.route_rows(probe({"203.0.113.7": "handy"}), ["vpn.example.org:51820"], "geekbook", vpns)
        self.assertEqual(r[0][0], "fail"); self.assertIn("DN-Handy", r[0][1]); self.assertIn("switch DN-Handy off", r[0][3])
        self.assertEqual(D.route_rows(probe({"203.0.113.7": "wlan0"}), ["vpn.example.org:51820"], "geekbook", vpns), [])   # normal way out
        self.assertEqual(D.route_rows(probe({"198.51.100.1": "geekbook"}), ["198.51.100.1:51820"], "geekbook", vpns), [])  # its own tunnel
        self.assertEqual(D.route_rows(probe({}), None, "geekbook", vpns), [])

    def test_siblings(self):
        geek = {"interface": "geekbook", "name": "DN-Geekbook", "endpoints": ["vpn.example.org:51820"], "networks": ["192.168.9.0/24"]}
        handy = {"interface": "handy", "name": "DN-Handy", "endpoints": ["VPN.example.org:51820"], "networks": ["192.168.9.0/24", "192.168.1.0/24"]}
        r = D.sibling_rows(geek, [geek, handy], set())
        self.assertEqual(len(r), 1); self.assertIn("same server", r[0][1]); self.assertIn("one", r[0][3])
        other = dict(handy, endpoints=["other.example.org:51820"])
        self.assertEqual(D.sibling_rows(geek, [geek, other], set()), [])                         # not both on → nothing
        r = D.sibling_rows(geek, [geek, other], {"geekbook", "handy"})
        self.assertIn("also carries 192.168.9.0/24", r[0][1])
        full = dict(other, networks=["0.0.0.0/0"])
        self.assertEqual(D.sibling_rows(geek, [geek, full], {"geekbook", "handy"}), [])          # full tunnel: route check covers it


if __name__ == "__main__":
    unittest.main()
