"""sync.py – words, keys, vault, merge, apply, one round with a fake way. No network."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import cryptography  # noqa: F401
    HAVE_CRYPTO = True
except ImportError:
    HAVE_CRYPTO = False
import sync as S

ZERO = bytes(32)                     # BIP39 test vector: 32 zero bytes → "abandon" × 23 + "art"


class Words(unittest.TestCase):
    def test_bip39_vectors(self):
        self.assertEqual(S.to_words(ZERO), ["abandon"] * 23 + ["art"])
        self.assertEqual(S.to_words(b"\x7f" * 32)[-1], "title")             # official vector 7f…7f ends with "title"
        self.assertEqual(S.from_words(" ".join(["abandon"] * 23 + ["art"])), ZERO)

    def test_roundtrip_and_lenient_typing(self):
        e = S.new_entropy(); w = S.to_words(e)
        self.assertEqual(len(w), 24)
        self.assertEqual(S.from_words(" ".join(w)), e)
        self.assertEqual(S.from_words("\n".join(f"{n + 1}. {x[:4].upper()}" for n, x in enumerate(w))), e)   # numbered, 4 letters, caps
        typo = [x if len(x) < 5 else x[:4] + "zz" for x in w]                                                # typos after letter 4 don't matter
        self.assertEqual(S.from_words(", ".join(typo)), e)

    def test_errors(self):
        w = ["abandon"] * 23 + ["art"]
        with self.assertRaises(S.SyncError) as c: S.from_words(" ".join(w[:23]))
        self.assertEqual((c.exception.code, c.exception.where), ("SYNC_COUNT", "23"))
        with self.assertRaises(S.SyncError) as c: S.from_words(" ".join(w[:4] + ["qqqq"] + w[5:]))
        self.assertEqual((c.exception.code, c.exception.where), ("SYNC_UNKNOWN", "5"))
        with self.assertRaises(S.SyncError) as c: S.from_words(" ".join(["abandon"] * 24))          # valid words, wrong checksum
        self.assertEqual(c.exception.code, "SYNC_CHECK")

    def test_wordlist_guard(self):
        self.assertEqual(len(S.wordlist()), 2048)
        self.assertEqual(len({x[:4] for x in S.wordlist()}), 2048)                                    # 4 letters always enough


VPN = {"name": "Office", "interface": "office", "type": "wireguard", "full_tunnel": False, "networks": ["10.9.0.0/24"],
       "dns": [], "endpoints": ["vpn.example.org:51820"], "checks": ["NAS=10.9.0.5:445"], "changed": 100.0, "config_here": True}


class Merge(unittest.TestCase):
    def test_local_items_whitelist(self):
        it = S.local_items([dict(VPN, secret_note="x")], {"name": "Home", "changed": 5, "local_only": 1}, {"gone": 50.0})
        self.assertNotIn("config_here", it["vpn:office"]["data"]); self.assertNotIn("secret_note", it["vpn:office"]["data"])
        self.assertNotIn("local_only", it["home"]["data"])
        self.assertEqual(it["vpn:gone"], {"t": 50.0, "deleted": True})
        self.assertNotIn("vpn:office", S.local_items([dict(VPN, removed_elsewhere=True)], None, {}))

    def test_merge_newest_wins(self):
        a = {"vpn:office": {"t": 100, "data": {"name": "A"}}}
        b = {"vpn:office": {"t": 200, "data": {"name": "B"}}, "home": {"t": 1, "data": {}}}
        self.assertEqual(S.merge(a, b)["vpn:office"]["data"]["name"], "B")
        self.assertEqual(S.merge(b, a)["vpn:office"]["data"]["name"], "B")
        self.assertIn("home", S.merge(a, b))
        self.assertEqual(S.merge({"vpn:office": {"t": 200, "data": {"name": "mine"}}}, b)["vpn:office"]["data"]["name"], "mine")   # tie → local

    def test_apply(self):
        m = {"vpn:office": {"t": 300.0, "data": {**{k: VPN[k] for k in S.VPN_FIELDS if k in VPN}, "name": "Office new", "changed": 300.0}},
             "vpn:lab": {"t": 50.0, "data": {"interface": "lab", "name": "Lab"}}}
        ps, home, rep = S.apply(m, [dict(VPN)], None)
        self.assertEqual(rep["updated"], ["Office new"]); self.assertEqual(rep["added"], ["Lab"])
        self.assertTrue(ps[0]["config_here"])                                    # local field kept
        self.assertFalse(next(p for p in ps if p["interface"] == "lab")["config_here"])   # arrived by sync: no config here
        # removal from another device
        gone = {"vpn:office": {"t": 500.0, "deleted": True}, "vpn:lab": {"t": 500.0, "deleted": True}}
        ps2, _, rep = S.apply(gone, ps, None)
        self.assertEqual(rep["removed"], ["Lab"])                                # no config here → off the list
        self.assertEqual(rep["marked"], ["Office new"])                          # config here → only marked, you decide
        self.assertTrue(ps2[0]["removed_elsewhere"])
        _, _, rep = S.apply({"vpn:office": {"t": 50.0, "deleted": True}}, [dict(VPN)], None)
        self.assertFalse(S.changed_anything(rep))                                # older removal than my change → ignored
        _, _, rep = S.apply({"vpn:x": {"t": 1, "data": {"interface": "evil"}}}, [], None)
        self.assertEqual(rep["added"], [])                                       # key/content mismatch → ignored
        bad = "../../etc/x"
        _, _, rep = S.apply({f"vpn:{bad}": {"t": 1, "data": {"interface": bad}}}, [], None)
        self.assertEqual(rep["added"], [])                                       # not a valid interface name → ignored

    def test_apply_home(self):
        _, h, rep = S.apply({"home": {"t": 9.0, "data": {"login_server": "https://hs.example.org", "changed": 9.0, "x": 1}}}, [], {"name": "H", "changed": 1})
        self.assertTrue(rep["home"]); self.assertEqual((h["name"], h["login_server"]), ("H", "https://hs.example.org")); self.assertNotIn("x", h)


@unittest.skipUnless(HAVE_CRYPTO, "cryptography not installed")
class Vault(unittest.TestCase):
    def test_seal_open(self):
        e = S.new_entropy(); items = {"vpn:office": {"t": 1.0, "data": {"interface": "office"}}}
        text = S.seal(items, e)
        self.assertNotIn("office", text)                                         # nothing readable
        self.assertEqual(S.open_vault(text, e), items)
        with self.assertRaises(S.SyncError) as c: S.open_vault(text, S.new_entropy())
        self.assertEqual(c.exception.code, "SYNC_BROKEN")
        bad = text.replace('"version": 1', '"version": 1, "x": 0')               # unknown header field is fine …
        self.assertEqual(S.open_vault(bad, e), items)
        import json; f = json.loads(text); f["id"] = "0" * 64
        with self.assertRaises(S.SyncError): S.open_vault(json.dumps(f), e)    # … a changed one is not
        with self.assertRaises(S.SyncError) as c: S.open_vault("{}", e)
        self.assertEqual(c.exception.code, "SYNC_NOT_OURS")
        d1, d2 = S.derive(e)
        self.assertNotEqual(d1, d2.hex()); self.assertEqual(S.derive(e), (d1, d2))
        self.assertRegex(S.file_name(e), r"^mazewalker-[0-9a-f]{16}\.sync$")

    def test_state_file_private(self):
        p = os.path.join(tempfile.mkdtemp(), "sync.json")
        S.save_state({"entropy": "00" * 32, "way": "git"}, p)
        self.assertEqual(os.stat(p).st_mode & 0o777, 0o600)
        S.remember_delete("office", p)
        self.assertIn("office", S.load_state(p)["deleted"])
        self.assertEqual(S.load_state(os.path.join(tempfile.mkdtemp(), "none.json")), {})


class FakeWay:
    """In-memory storage. reject_next = simulate another device pushing in between."""
    def __init__(self): self.files, self.reject_next, self.pushes = {}, 0, 0
    def fetch(self, name): return self.files.get(name)
    def push(self, name, text):
        if self.reject_next:
            self.reject_next -= 1; return False
        self.pushes += 1; self.files[name] = text; return True


@unittest.skipUnless(HAVE_CRYPTO, "cryptography not installed")
class Round(unittest.TestCase):
    def test_two_devices(self):
        way, e = FakeWay(), S.new_entropy()
        st_pc, st_lap = {"entropy": e.hex()}, {"entropy": e.hex()}
        saved = {}
        rep = S.sync_once(way, st_pc, [dict(VPN)], {"name": "Home", "changed": 10.0}, save=lambda p, h: saved.update(pc=(p, h)))
        self.assertTrue(rep["pushed"]); self.assertNotIn("pc", saved)           # first device: nothing came in
        with self.assertRaises(S.SyncError) as c:
            S.sync_once(FakeWay(), {"entropy": S.new_entropy().hex()}, [], None, joining=True)
        self.assertEqual(c.exception.code, "SYNC_EMPTY")                         # wrong words / wrong repo → nothing changes
        rep = S.sync_once(way, st_lap, [], None, joining=True, save=lambda p, h: saved.update(lap=(p, h)))
        lap_ps, lap_home = saved["lap"]
        self.assertEqual(rep["added"], ["Office"]); self.assertFalse(lap_ps[0]["config_here"]); self.assertEqual(lap_home["name"], "Home")
        self.assertFalse(rep["pushed"])                                          # nothing new to upload
        # laptop renames, PC syncs and gets it; someone pushes in between once → retry
        lap_ps[0].update(name="Office (laptop edit)", changed=200.0)
        way.reject_next = 1
        S.sync_once(way, st_lap, lap_ps, lap_home)
        S.sync_once(way, st_pc, [dict(VPN)], {"name": "Home", "changed": 10.0}, save=lambda p, h: saved.update(pc=(p, h)))
        self.assertEqual(saved["pc"][0][0]["name"], "Office (laptop edit)")
        self.assertTrue(saved["pc"][0][0]["config_here"])                        # the PC keeps its own config flag

    def test_busy(self):
        way, e = FakeWay(), S.new_entropy(); way.reject_next = 9
        with self.assertRaises(S.SyncError) as c:
            S.sync_once(way, {"entropy": e.hex()}, [dict(VPN)], None)
        self.assertEqual(c.exception.code, "SYNC_BUSY")


if __name__ == "__main__":
    unittest.main()
