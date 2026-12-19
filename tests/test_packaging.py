"""0.8.4 – AUR packaging: PKGBUILD version + files, its real package() into a temp folder, the installed copy
starts (--version), the launcher entry, install.sh --system (per-user part only). No root, no makepkg needed."""
import os, re, shutil, subprocess, sys, tempfile, unittest
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def shim(folder: str, name: str, target: str) -> None:
    """A tiny wrapper, not a symlink: a venv's Python only finds its libraries when started by its real path."""
    p = os.path.join(folder, name)
    with open(p, "w") as f:
        f.write(f'#!/bin/sh\nexec "{target}" "$@"\n')
    os.chmod(p, 0o755)
PKGBUILD = os.path.join(REPO, "packaging", "aur", "PKGBUILD")


def version() -> str:
    return re.search(r'^VERSION = "([^"]+)"', read(os.path.join(REPO, "mazewalker.py")), re.M).group(1)


class Packaging(unittest.TestCase):
    def test_pkgver_matches(self):
        self.assertIn(f"\npkgver={version()}\n", read(PKGBUILD))          # release.sh relies on this

    def test_desktop_entry(self):
        d = read(os.path.join(REPO, "packaging", "mazewalker.desktop"))
        for line in ("Exec=mazewalker", "Icon=mazewalker", "Terminal=true"):
            self.assertIn(f"\n{line}\n", d)
        if shutil.which("desktop-file-validate"):
            subprocess.run(["desktop-file-validate", os.path.join(REPO, "packaging", "mazewalker.desktop")], check=True)

    def test_package_function(self):
        """Run PKGBUILD's package() like makepkg would (srcdir = a copy of the tracked files) and start the result."""
        if not shutil.which("git") or not os.path.isdir(os.path.join(REPO, ".git")):
            self.skipTest("needs a git checkout")
        tmp = tempfile.mkdtemp(); ver = version()
        src = os.path.join(tmp, "src", f"mazewalker-{ver}"); pkg = os.path.join(tmp, "pkg")
        files = subprocess.run(["git", "-C", REPO, "ls-files", "-co", "--exclude-standard"], capture_output=True, text=True, check=True).stdout.split()
        for f in files:
            if os.path.isfile(os.path.join(REPO, f)):
                os.makedirs(os.path.dirname(os.path.join(src, f)), exist_ok=True)
                shutil.copy2(os.path.join(REPO, f), os.path.join(src, f))
        bindir = os.path.join(tmp, "bin"); os.makedirs(bindir)
        shim(bindir, "python", sys.executable)                                      # PKGBUILD calls 'python' (Arch name)
        env = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}")
        script = f'set -e; source "{PKGBUILD}"; srcdir="{tmp}/src"; pkgdir="{pkg}"; cd "$srcdir"; package'
        subprocess.run(["bash", "-c", script], env=env, check=True)
        share = os.path.join(pkg, "usr/share/mazewalker")
        for f in ("mazewalker.py", "sync.py", "system.py", "install.sh", "root_add.sh", "assets/bip39-english.txt", "assets/icon.svg"):
            self.assertTrue(os.path.exists(os.path.join(share, f)), f)
        for f in ("usr/bin/mazewalker", "usr/share/applications/mazewalker.desktop", "usr/share/icons/hicolor/scalable/apps/mazewalker.svg",
                  "usr/share/licenses/mazewalker/LICENSE"):
            self.assertTrue(os.path.exists(os.path.join(pkg, f)), f)
        self.assertTrue(os.access(os.path.join(pkg, "usr/bin/mazewalker"), os.X_OK))
        self.assertIn("/usr/share/mazewalker/mazewalker.py", read(os.path.join(pkg, "usr/bin/mazewalker")))
        self.assertFalse(any(n.endswith((".patch", ".orig")) for n in os.listdir(share)))
        try:
            import textual, cryptography  # noqa: F401
        except ImportError:
            return                                                                  # can't start the window code without them
        out = subprocess.run([sys.executable, os.path.join(share, "mazewalker.py"), "--version"], capture_output=True, text=True, check=True).stdout
        self.assertEqual(out.strip(), f"MazeWalker {ver}")
        self.assertEqual(len(read(os.path.join(share, "assets/bip39-english.txt")).split()), 2048)

    def test_install_system_mode(self):
        """install.sh --system: no venv, no ~/.local command/launcher – only the per-user part."""
        home = tempfile.mkdtemp(); stub = tempfile.mkdtemp()
        shim(stub, "python3", sys.executable)
        with open(os.path.join(stub, "tailscale"), "w") as f:                   # never call the real one (it would ask sudo)
            f.write(f'#!/bin/sh\necho \'"OperatorUser": "{os.environ.get("USER", "u")}"\'\n')
        os.chmod(os.path.join(stub, "tailscale"), 0o755)
        env = dict(os.environ, HOME=home, PATH=f"{stub}:{os.environ['PATH']}", USER=os.environ.get("USER", "u"),
                   MAZEWALKER_PROFILES=os.path.join(home, "p.json"), XDG_DATA_HOME="")
        r = subprocess.run(["bash", os.path.join(REPO, "install.sh"), "--system"], env=env, capture_output=True, text=True)
        try:
            import textual, cryptography  # noqa: F401
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        except ImportError:
            pass                                                                    # final library check fails without them – fine
        self.assertIn("system package", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(home, ".local/bin/mazewalker")))
        self.assertFalse(os.path.exists(os.path.join(home, ".local/share/mazewalker/venv")))
        self.assertFalse(os.path.exists(os.path.join(home, ".local/share/applications/mazewalker.desktop")))


if __name__ == "__main__":
    unittest.main()
