"""Tests for vault.py – fake data, real encryption (skipped if 'cryptography' isn't installed)."""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import vault
try:
    import cryptography  # noqa: F401
except ImportError:
    cryptography = None

HOME = {"name": "Home VPN", "login_server": "https://hs.example.org", "up_flags": "--accept-routes", "test_name": "", "checks": []}
PROFS = [{"name": "Office", "interface": "office", "full_tunnel": False}, {"name": "Lab", "interface": "lab", "full_tunnel": True}]
CONF = "[Interface]\nPrivateKey = FAKEKEY=\n[Peer]\nPublicKey = P=\nAllowedIPs = 10.0.0.0/24\n"

class Plain(unittest.TestCase):
    def test_plain_roundtrip(self):
        text = vault.pack(HOME, PROFS, None, "")
        self.assertFalse(vault.is_encrypted(text))
        d = vault.unpack(text)
        self.assertEqual(d["profiles"], PROFS); self.assertEqual(d["home"], HOME)
    def test_keys_never_plain(self):
        with self.assertRaisesRegex(ValueError, "VAULT_NEED_PASSWORD"):
            vault.pack(HOME, PROFS, {"office": CONF}, "")
        f = json.loads(vault.pack(HOME, PROFS, None, "")); f["configs"] = {"office": CONF}      # hand-edited file
        with self.assertRaisesRegex(ValueError, "VAULT_NOT_OURS"):
            vault.unpack(json.dumps(f))
    def test_not_ours_and_newer(self):
        for bad in ("hello", "[]", '{"format": "other"}'):
            with self.assertRaisesRegex(ValueError, "VAULT_NOT_OURS"):
                vault.unpack(bad)
        f = json.loads(vault.pack(None, [], None, "")); f["version"] = 99
        with self.assertRaisesRegex(ValueError, "VAULT_NEWER"):
            vault.unpack(json.dumps(f))
    def test_plan_never_overwrites(self):
        d = {"home": HOME, "profiles": PROFS, "configs": {"office": CONF, "lab": CONF}}
        pl = vault.plan(d, ["lab"], have_home=True)
        self.assertEqual([p["interface"] for p in pl["add"]], ["office"])
        self.assertEqual([p["interface"] for p in pl["skip"]], ["lab"])
        self.assertEqual(list(pl["configs"]), ["office"])                  # config of a skipped VPN is not installed
        self.assertIsNone(pl["home"]); self.assertTrue(pl["home_skipped"])
        self.assertEqual(vault.plan(d, [], have_home=False)["home"], HOME)

@unittest.skipIf(cryptography is None, "cryptography not installed")
class Encrypted(unittest.TestCase):
    def test_roundtrip_and_no_plaintext(self):
        text = vault.pack(HOME, PROFS, {"office": CONF}, "correct horse battery")
        self.assertTrue(vault.is_encrypted(text))
        for leak in ("FAKEKEY", "hs.example.org", "Office"):
            self.assertNotIn(leak, text)
        d = vault.unpack(text, "correct horse battery")
        self.assertEqual(d["configs"]["office"], CONF)
    def test_wrong_password_and_tamper(self):
        text = vault.pack(HOME, PROFS, None, "correct horse battery")
        with self.assertRaisesRegex(ValueError, "VAULT_PASSWORD"):
            vault.unpack(text, "wrong password!!")
        f = json.loads(text); f["kdf"]["iterations"] = 1                   # weaken the header → must fail
        with self.assertRaisesRegex(ValueError, "VAULT_PASSWORD"):
            vault.unpack(json.dumps(f), "correct horse battery")
    def test_short_password(self):
        with self.assertRaisesRegex(ValueError, "VAULT_SHORT_PASSWORD"):
            vault.pack(HOME, PROFS, None, "short")

if __name__ == "__main__":
    unittest.main()
