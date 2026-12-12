"""system.py – tool paths, package manager, install hints. Fake folders, nothing installed."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import system as Y


class System(unittest.TestCase):
    def test_tool_path_finds_sbin(self):
        d = tempfile.mkdtemp(); tool = os.path.join(d, "wg-quick")
        with open(tool, "w") as f: f.write("#!/bin/sh\n")
        os.chmod(tool, 0o755)
        with mock.patch.dict(os.environ, {"PATH": "/nonexistent"}), mock.patch.object(Y, "SBIN_DIRS", (d,)):
            self.assertEqual(Y.tool_path("wg-quick"), tool)                  # not in PATH, found in sbin (Debian user)
            self.assertEqual(Y.rule_path("wg-quick"), tool)
            self.assertIsNone(Y.tool_path("nope"))
            self.assertEqual(Y.rule_path("nope"), "/usr/bin/nope")           # fallback: rule never matches, opens nothing

    def test_hints(self):
        self.assertEqual(Y.install_hint("wg-quick", "pacman"), "sudo pacman -S wireguard-tools")
        self.assertEqual(Y.install_hint("wg-quick", "dnf"), "sudo dnf install wireguard-tools")
        self.assertIn("rpm-ostree install wireguard-tools", Y.install_hint("wg-quick", "rpm-ostree"))
        self.assertIn("reboot", Y.install_hint("git", "rpm-ostree"))
        self.assertEqual(Y.install_hint("notify-send", "apt"), "sudo apt install libnotify-bin")
        self.assertEqual(Y.install_hint("resolvconf", "pacman"), "sudo pacman -S systemd-resolvconf")
        self.assertEqual(Y.install_hint("resolvconf", "apt"), "")              # not sure of the name → generic text
        self.assertEqual(Y.install_hint("git", ""), "")                        # unknown system

    def test_manager(self):
        root = tempfile.mkdtemp(); os.makedirs(os.path.join(root, "run"))
        have = {"dnf"}
        with mock.patch.object(Y, "tool_path", lambda n: f"/usr/bin/{n}" if n in have else None):
            self.assertEqual(Y.manager(root), "dnf")
            open(os.path.join(root, "run", "ostree-booted"), "w").close(); have.add("rpm-ostree")
            self.assertEqual(Y.manager(root), "rpm-ostree")                    # Fedora Atomic / Bazzite
            have.clear()
            self.assertEqual(Y.manager(root), "")


if __name__ == "__main__":
    unittest.main()
