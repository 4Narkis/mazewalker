"""Tests for wgconf.py – fake configs only (no real keys)."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wgconf

FULL = """[Interface]
PrivateKey = FAKEFAKEFAKE=
Address = 10.9.0.2/32
DNS = 10.9.0.1
PostUp = iptables -A FORWARD -i %i -j ACCEPT
predown = echo bye   # lower case still counts

[Peer]
PublicKey = FAKEPUB=
Endpoint = vpn.example.org:51820
AllowedIPs = 0.0.0.0/0, ::/0
"""
SPLIT = FULL.replace("0.0.0.0/0, ::/0", "192.168.1.0/24").replace("PostUp", "#PostUp").replace("predown = echo bye   # lower case still counts\n", "")

class T(unittest.TestCase):
    def test_full_and_hooks(self):
        i = wgconf.inspect(FULL)
        self.assertTrue(i.ok); self.assertTrue(i.full_tunnel); self.assertTrue(i.has_dns)
        self.assertEqual(len(i.hooks), 2); self.assertEqual(i.endpoints, ["vpn.example.org:51820"])
    def test_split_no_hooks(self):
        i = wgconf.inspect(SPLIT)
        self.assertTrue(i.ok); self.assertFalse(i.full_tunnel); self.assertEqual(i.hooks, [])
        self.assertEqual(i.allowed_ips, ["192.168.1.0/24"])
    def test_table_off_is_not_full(self):
        self.assertFalse(wgconf.inspect(FULL.replace("DNS =", "Table = off\nDNS =")).full_tunnel)
    def test_broken(self):
        self.assertEqual(wgconf.inspect("hello").error, "CONF_NO_INTERFACE")
        self.assertEqual(wgconf.inspect("[Interface]\nPrivateKey = x\n").error, "CONF_NO_PEER")
        self.assertEqual(wgconf.inspect("[Interface]\n[Peer]\n").error, "CONF_NO_KEY")
    def test_strip_keeps_lines_visible(self):
        out = wgconf.strip_hooks(FULL)
        self.assertEqual(wgconf.inspect(out).hooks, [])
        self.assertIn("# removed by MazeWalker (root command): PostUp", out)
        self.assertIn("PrivateKey = FAKEFAKEFAKE=", out)
    def test_dns_suggestions(self):
        i = wgconf.inspect(FULL.replace("DNS = 10.9.0.1", "DNS = 192.168.6.1, corp.local"))
        self.assertEqual(i.dns, ["192.168.6.1"])                 # search domain is not a server
        self.assertEqual(wgconf.suggestions(i), ["DNS=192.168.6.1"])
        self.assertEqual(wgconf.suggestions(wgconf.inspect(FULL.replace("DNS = 10.9.0.1\n", ""))), [])
    def test_edit_split_dns_mtu(self):
        vals, errs = wgconf.check_edits(False, "192.168.6.0/24, 10.0.0.7", "192.168.6.1", "1280")
        self.assertEqual(errs, [])
        self.assertEqual(vals["allowed"], ["192.168.6.0/24", "10.0.0.7/32"])
        out = wgconf.apply_edits(FULL, **vals)
        st = wgconf.settings(out)
        self.assertEqual(st["allowed"], ["192.168.6.0/24", "10.0.0.7/32"])
        self.assertEqual(st["dns"], "192.168.6.1"); self.assertEqual(st["mtu"], "1280")
        self.assertIn("PrivateKey = FAKEFAKEFAKE=", out); self.assertIn("Endpoint = vpn.example.org:51820", out)
        self.assertFalse(wgconf.inspect(out).full_tunnel)
        self.assertIn("MTU = 1280", out.split("[Peer]")[0])                          # MTU lands in [Interface]
    def test_edit_full_and_remove_dns(self):
        vals, errs = wgconf.check_edits(True, "", "", "")
        out = wgconf.apply_edits(SPLIT, **vals)
        self.assertTrue(wgconf.inspect(out).full_tunnel)
        self.assertEqual(wgconf.settings(out)["dns"], "")
        self.assertIn("# removed by MazeWalker: DNS = 10.9.0.1", out)                  # kept visible, not deleted
    def test_edit_errors(self):
        self.assertEqual(wgconf.check_edits(False, "", "", "")[1], ["EDIT_NO_NET"])
        self.assertEqual(wgconf.check_edits(False, "300.1.1.0/24", "", "")[1], ["EDIT_NET", "EDIT_NO_NET"])
        self.assertEqual(wgconf.check_edits(True, "", "", "99")[1], ["EDIT_MTU"])
        self.assertEqual(wgconf.settings(FULL + "\n[Peer]\nPublicKey = X=\nAllowedIPs = 10.0.0.0/8\n")["peers"], 2)
    def test_iface(self):
        self.assertEqual(wgconf.iface_error("office-wg"), "")
        self.assertEqual(wgconf.iface_error(""), "IFACE_EMPTY")
        self.assertEqual(wgconf.iface_error("a" * 16), "IFACE_TOO_LONG")
        self.assertEqual(wgconf.iface_error("a b"), "IFACE_CHARS")
        self.assertEqual(wgconf.iface_error("a=b"), "IFACE_CHARS")
        s = wgconf.iface_from_filename("/x/Office VPN (Laptop).conf")
        self.assertEqual(wgconf.iface_error(s), ""); self.assertEqual(s, "Office-VPN-Lapt")

if __name__ == "__main__":
    unittest.main()
