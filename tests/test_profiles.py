"""Tests for profiles.py – temp folder only."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import profiles

class T(unittest.TestCase):
    def setUp(self):
        self.f = os.path.join(tempfile.mkdtemp(), "sub", "profiles.json")
    def test_add_remove_backup(self):
        self.assertEqual(profiles.load(self.f), [])
        self.assertEqual(profiles.add({"name": "A", "interface": "a"}, self.f), "")
        self.assertEqual(profiles.add({"name": "A2", "interface": "a"}, self.f), "PROFILE_EXISTS")
        profiles.add({"name": "B", "interface": "b"}, self.f)
        self.assertEqual([p["interface"] for p in profiles.load(self.f)], ["a", "b"])
        with open(self.f) as fh: self.assertIn("_info", json.load(fh))
        self.assertTrue(profiles.remove("a", self.f)); self.assertFalse(profiles.remove("zz", self.f))
        self.assertEqual([p["interface"] for p in profiles.load(self.f)], ["b"])
        self.assertTrue(os.path.exists(self.f + ".bak"))
    def test_broken_file_kept(self):
        os.makedirs(os.path.dirname(self.f))
        with open(self.f, "w") as fh: fh.write("{broken")
        self.assertEqual(profiles.load(self.f), [])
        profiles.add({"interface": "c"}, self.f)
        with open(self.f + ".bak") as fh: self.assertEqual(fh.read(), "{broken")
    def test_home_kept_separately(self):
        self.assertEqual(profiles.load_home(self.f)["login_server"], "")                  # default: tailscale.com
        profiles.add({"interface": "a"}, self.f)
        with open(self.f) as fh: self.assertNotIn("home", json.load(fh))                  # not written until set
        profiles.save_home(dict(profiles.HOME_DEFAULT, login_server="https://hs.example.org"), self.f)
        profiles.add({"interface": "b"}, self.f)                                           # saving profiles keeps home
        self.assertEqual(profiles.load_home(self.f)["login_server"], "https://hs.example.org")
        profiles.update("a", {"name": "A!"}, self.f)
        self.assertEqual(profiles.load(self.f)[0]["name"], "A!")
    def test_checks(self):
        good, bad = profiles.parse_checks("File server=192.168.1.8:445, bad, gateway=192.168.6.1, Y=h:99999, Z=h:22, =x, W=a b")
        self.assertEqual(good, ["File server=192.168.1.8:445", "gateway=192.168.6.1", "Z=h:22"])
        self.assertEqual(bad, ["bad", "Y=h:99999", "=x", "W=a b"])      # shown to the user, never dropped silently
        self.assertEqual(profiles.parse_checks(""), ([], []))

if __name__ == "__main__":
    unittest.main()
