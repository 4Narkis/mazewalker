"""notify.py + the window's tell_changes: who gets a desktop message when. notify-send is faked."""
import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MAZEWALKER_LANG", "en")
import notify as N

P = (1, "Server answers?  NEVER", "")


class Changes(unittest.TestCase):
    def test_changes(self):
        self.assertEqual(N.changes({}, {"office": P}), ([], []))                          # first check after start: quiet
        self.assertEqual(N.changes({"office": None}, {"office": P}), (["office"], []))     # works → broken
        self.assertEqual(N.changes({"office": P}, {"office": (3, "other", "")}), ([], [])) # still broken
        self.assertEqual(N.changes({"office": P}, {"office": None}), ([], ["office"]))     # works again
        self.assertEqual(N.changes({"office": P}, {"office": "off"}), ([], []))            # you switched it off
        self.assertEqual(N.changes({"office": "off"}, {"office": P}), ([], []))            # you switched it on, it fails: you see it

    def test_desktop(self):
        calls = []
        with mock.patch.object(N, "ENABLED", True), mock.patch.object(N.shutil, "which", lambda c: "/usr/bin/notify-send"), \
             mock.patch.object(N.subprocess, "run", lambda a, **k: calls.append(a) or mock.Mock(returncode=0)):
            self.assertTrue(N.desktop("Office: problem at step 1", "-x looks like an option", urgent=True))
        self.assertIn("critical", calls[0]); self.assertEqual(calls[0][-3:], ["--", "Office: problem at step 1", "-x looks like an option"])
        with mock.patch.object(N.shutil, "which", lambda c: None):
            self.assertFalse(N.desktop("a", "b"))                                           # no notify-send → no error
        with mock.patch.object(N, "ENABLED", False):
            self.assertFalse(N.desktop("a", "b"))


class Window(unittest.TestCase):
    def test_tell_changes(self):
        try:
            import mazewalker as M
        except ImportError:
            self.skipTest("Textual not installed")
        app = M.MazeWalker.__new__(M.MazeWalker)
        app.problems, app.problem_since, app.home, app.profiles = {}, {}, {}, [{"interface": "office", "name": "Office"}]
        sent, inwin = [], []
        app.notify = lambda *a, **k: inwin.append(a)
        with mock.patch.object(M.notify, "desktop", lambda h, b, urgent=False: sent.append((h, b)) or True), \
             mock.patch.object(M.time, "time", lambda: 1000.0):
            app.tell_changes({"office": None}); self.assertEqual(sent, [])
            app.tell_changes({"office": P}); self.assertEqual(sent[-1][0], "Office: problem at step 1")
        with mock.patch.object(M.notify, "desktop", lambda h, b, urgent=False: sent.append((h, b)) or True), \
             mock.patch.object(M.time, "time", lambda: 1180.0):
            app.tell_changes({"office": None})
        self.assertEqual(sent[-1], ("Office works again", "was broken for 3 min"))
        with mock.patch.object(M.notify, "desktop", lambda *a, **k: False):                # no notify-send → in the window
            app.tell_changes({"office": P})
        self.assertEqual(len(inwin), 1)


if __name__ == "__main__":
    unittest.main()
