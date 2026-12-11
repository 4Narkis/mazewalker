"""history.py – drop periods open/close, cap, stale close. Temp file only."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import history as H


class History(unittest.TestCase):
    def setUp(self):
        self.f = os.path.join(tempfile.mkdtemp(), "h.json")

    def test_open_close(self):
        self.assertFalse(H.record({"office": None}, 100, self.f))                   # nothing happened → no file write
        self.assertFalse(os.path.exists(self.f))
        self.assertTrue(H.record({"office": (1, "Server answers?  NEVER")}, 100, self.f))
        self.assertFalse(H.record({"office": (3, "other step")}, 130, self.f))      # still the same drop
        self.assertTrue(H.record({"office": None}, 280, self.f))
        e = H.load(self.f)["office"]
        self.assertEqual(len(e), 1)
        self.assertEqual((e[0]["step"], e[0]["start"], e[0]["end"]), (1, 100, 280))
        self.assertEqual(H.duration(e[0]), 180)
        with open(self.f) as fh: self.assertIn("_info", json.load(fh))

    def test_cap_and_stale(self):
        for n in range(H.MAX_EVENTS + 5):
            H.record({"home": (2, "x")}, n * 10, self.f); H.record({"home": None}, n * 10 + 5, self.f)
        self.assertEqual(len(H.load(self.f)["home"]), H.MAX_EVENTS)
        H.record({"home": (1, "y")}, 9999, self.f)
        self.assertIsNone(H.load(self.f)["home"][-1]["end"])
        self.assertEqual(H.duration(H.load(self.f)["home"][-1], now=10009), 10)      # open: until now
        H.close_stale(self.f)                                                         # app restarted
        self.assertEqual(H.load(self.f)["home"][-1]["end"], "?")
        self.assertIsNone(H.duration(H.load(self.f)["home"][-1]))
        self.assertTrue(H.record({"home": (1, "y")}, 20000, self.f))                 # new drop after restart = new event

    def test_broken_file(self):
        with open(self.f, "w") as fh: fh.write("{broken")
        self.assertEqual(H.load(self.f), {})


if __name__ == "__main__":
    unittest.main()
