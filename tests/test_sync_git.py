"""sync_git.py – real git against a local bare repo (no network): two devices, push race, errors."""
import os, shutil, subprocess, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sync_git as G
from sync import SyncError

HAVE_GIT = shutil.which("git") is not None


@unittest.skipUnless(HAVE_GIT, "git not installed")
class Git(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.remote = os.path.join(self.tmp, "sync.git")
        subprocess.run(["git", "init", "-q", "--bare", self.remote], check=True)

    def way(self, name):
        return G.GitWay(self.remote, "main", cache=os.path.join(self.tmp, name))

    def test_empty_then_two_devices(self):
        pc, lap = self.way("pc"), self.way("lap")
        self.assertIsNone(pc.fetch("v.sync"))                                    # new empty repo
        self.assertTrue(pc.push("v.sync", "one\n"))
        self.assertEqual(lap.fetch("v.sync"), "one\n")
        self.assertTrue(lap.push("v.sync", "two\n"))
        self.assertFalse(pc.push("v.sync", "three\n"))                           # pc didn't fetch "two" → rejected, not forced
        self.assertEqual(pc.fetch("v.sync"), "two\n")                            # fetch throws away our rejected commit
        self.assertTrue(pc.push("v.sync", "three\n"))
        self.assertEqual(lap.fetch("v.sync"), "three\n")
        log = subprocess.run(["git", "--git-dir", self.remote, "log", "--format=%an <%ae> %s", "main"], capture_output=True, text=True).stdout
        self.assertTrue(all(l == "MazeWalker <sync@mazewalker.invalid> sync" for l in log.splitlines()))   # nothing personal
        self.assertTrue(pc.push("v.sync", "three\n"))                            # nothing changed → still fine

    def test_errors(self):
        with self.assertRaises(SyncError) as c:
            G.GitWay(os.path.join(self.tmp, "nope.git"), cache=os.path.join(self.tmp, "c")).fetch("v.sync")
        self.assertEqual(c.exception.code, "SYNC_NO_REPO")
        self.assertEqual(G.classify("git@gitea: Permission denied (publickey)."), "SYNC_AUTH")
        self.assertEqual(G.classify("ssh: Could not resolve hostname gitea.lan"), "SYNC_NET")
        self.assertEqual(G.classify("weird"), "SYNC_GIT")
        no_git = G.GitWay(self.remote, cache=os.path.join(self.tmp, "d"), run=lambda a, c, i: (127, "git: not found"))
        with self.assertRaises(SyncError) as c: no_git.fetch("v.sync")
        self.assertEqual(c.exception.code, "SYNC_NO_GIT")

    def test_batch_mode_never_asks(self):
        seen = {}
        def fake(args, cwd, interactive):
            seen["i"] = interactive; return 0, ""
        G.GitWay(self.remote, cache=os.path.join(self.tmp, "e"), run=fake).fetch("v.sync")
        self.assertFalse(seen["i"])


if __name__ == "__main__":
    unittest.main()
