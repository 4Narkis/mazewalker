"""Headless smoke test of the window (Textual run_test). Fakes: no tailscale, no WireGuard, temp VPN list.
Skipped when Textual isn't installed."""
import asyncio, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
tmp = tempfile.mkdtemp()
os.environ.update(MAZEWALKER_PROFILES=os.path.join(tmp, "p.json"), MAZEWALKER_HISTORY=os.path.join(tmp, "h.json"), MAZEWALKER_SYNC=os.path.join(tmp, "sync.json"), MAZEWALKER_SYNC_CACHE=os.path.join(tmp, "sync-git"), TS_BIN="no-tailscale-in-tests", VPN_CHECKS="", MAZEWALKER_LANG="en")
try:
    import textual  # noqa: F401
except ImportError:
    textual = None
import profiles
profiles.add({"name": "Office", "interface": "office", "type": "wireguard", "full_tunnel": True, "checks": []})

@unittest.skipIf(textual is None, "Textual not installed")
class T(unittest.TestCase):
    def test_list_and_add_screen(self):
        import mazewalker as vpn_top, wgconf
        from textual.widgets import DataTable, Checkbox, Input, Label
        from test_wgconf import FULL
        async def go():
            app = vpn_top.MazeWalker()
            async with app.run_test(size=(140, 40)) as pilot:
                await pilot.pause()
                t = app.query_one("#vpn-table", DataTable)
                self.assertEqual(t.row_count, 2)                                   # office + "add a VPN" row (no tailscale here)
                self.assertEqual(app.sel, "office")
                self.assertTrue(app.query_one("#peers").has_class("hidden"))      # home devices only for the home VPN
                app.steps = {"office": vpn_top.MazeWalker.wg_steps(app, profiles.load()[0])}; app.render_detail()
                self.assertIn("Switched off", str(app.query_one("#detail-body").render()))
                scr = vpn_top.AddVpn("/x/My VPN.conf", FULL, wgconf.inspect(FULL))
                app.push_screen(scr); await pilot.pause()
                self.assertTrue(scr.query_one("#strip", Checkbox).value)          # root commands: remove by default
                self.assertEqual(scr.query_one("#iface", Input).value, "My-VPN")
                scr.query_one("#iface", Input).value = "office"                     # already in list → error, no dismiss
                scr.save(); await pilot.pause()
                self.assertIn("already", str(scr.query_one("#err", Label).render()))
                results = []
                scr.dismiss = results.append
                scr.query_one("#iface", Input).value = "myvpn"
                scr.query_one("#checks", Input).value = "NAS=10.0.0.5:445, broken"
                scr.save(); await pilot.pause()
                self.assertEqual(results, [])                                       # bad target → stays open with message
                self.assertIn("broken", str(scr.query_one("#err", Label).render()))
                scr.suggest()                                                       # FULL has DNS 10.9.0.1
                self.assertEqual(scr.query_one("#checks", Input).value, "NAS=10.0.0.5:445, broken, DNS=10.9.0.1")
                scr.query_one("#checks", Input).value = "NAS=10.0.0.5:445, gw=10.9.0.1"
                scr.save()
                r = results[0]
                self.assertEqual(r["profile"]["interface"], "myvpn")
                self.assertEqual(r["profile"]["checks"], ["NAS=10.0.0.5:445", "gw=10.9.0.1"])
                self.assertEqual(r["profile"]["dns"], ["10.9.0.1"])
                self.assertNotIn("\nPostUp", r["text"])
        asyncio.run(go())

    def test_safety_switch_off(self):
        """Full tunnel, server never answers → wg-quick down after SAFETY_WAIT_S. Clock and commands faked."""
        import mazewalker as vpn_top
        from unittest import mock
        calls, clock = [], [0.0]
        fake_time = type("T", (), {"time": staticmethod(lambda: clock[0]), "sleep": staticmethod(lambda s: clock.__setitem__(0, clock[0] + s))})
        with mock.patch.object(vpn_top, "time", fake_time), mock.patch.object(vpn_top, "wg_handshake_age", lambda i: -1), \
             mock.patch.object(vpn_top, "wg_up", lambda i: True), \
             mock.patch.object(vpn_top, "run", lambda a, timeout=0: (calls.append(a), (0, ""))[1]):
            self._safety(vpn_top, calls)

    def _safety(self, vpn_top, calls):
        app = vpn_top.MazeWalker.__new__(vpn_top.MazeWalker)
        app.safety = {}; app.call_from_thread = lambda f, *a, **k: None
        p = {"name": "T", "interface": "t1", "full_tunnel": True}
        vpn_top.MazeWalker.safety_watch.__wrapped__(app, p)
        self.assertIn(["sudo", "-n", "wg-quick", "down", "t1"], calls)
        self.assertIn("t1", app.safety)
        self.assertTrue(any(c[0] == "ping" for c in calls))                         # it knocked first
        calls.clear(); app.safety = {}
        vpn_top.MazeWalker.safety_watch.__wrapped__(app, dict(p, full_tunnel=False))
        self.assertNotIn(["sudo", "-n", "wg-quick", "down", "t1"], calls)           # split: internet unaffected, stays on

    def test_shared_networks(self):
        import mazewalker as vpn_top
        t52 = "100.64.0.4 dev tailscale0\n10.1.1.0/24 dev tailscale0\nthrow 127.0.0.0/8\nfd7a:115c:a1e0::4 dev tailscale0\ndefault dev tailscale0\n"
        self.assertEqual(vpn_top.shared_networks(t52), ["10.1.1.0/24", "default"])

    def test_edit_screens(self):
        import mazewalker as vpn_top, wgconf, profiles
        from textual.widgets import Checkbox, Input, Label
        from test_wgconf import FULL
        async def go():
            app = vpn_top.MazeWalker()
            async with app.run_test(size=(140, 40)) as pilot:
                scr = vpn_top.EditVpn({"name": "T", "interface": "t", "dns": ["10.9.0.1"], "checks": []}, wgconf.settings(FULL))
                out = []; scr.dismiss = out.append
                app.push_screen(scr); await pilot.pause()
                self.assertTrue(scr.query_one("#full", Checkbox).value)
                scr.query_one("#full", Checkbox).value = False                         # split without networks → error
                scr.save(); await pilot.pause()
                self.assertEqual(out, []); self.assertIn("at least one", str(scr.query_one("#err", Label).render()))
                scr.query_one("#nets", Input).value = "192.168.6.0/24"
                scr.query_one("#mtu", Input).value = "1280"
                scr.save()
                self.assertEqual(out[0]["allowed"], ["192.168.6.0/24"]); self.assertEqual(out[0]["mtu"], "1280")
                app.pop_screen()
                h = vpn_top.EditHome(profiles.HOME_DEFAULT); hout = []; h.dismiss = hout.append
                app.push_screen(h); await pilot.pause()
                h.query_one("#server", Input).value = "http://x"                       # must be https
                h.save(); await pilot.pause(); self.assertEqual(hout, [])
                h.query_one("#server", Input).value = "https://hs.example.org"
                h.query_one("#checks", Input).value = "NAS=10.1.1.5"
                h.save()
                self.assertEqual(hout[0]["login_server"], "https://hs.example.org"); self.assertEqual(hout[0]["checks"], ["NAS=10.1.1.5"])
        asyncio.run(go())

    def test_export_dialog(self):
        import mazewalker as vpn_top
        from textual.widgets import Checkbox, Input, Label
        async def go():
            app = vpn_top.MazeWalker()
            async with app.run_test(size=(140, 40)) as pilot:
                d = vpn_top.ExportDlg(); out = []; d.dismiss = out.append
                app.push_screen(d); await pilot.pause()
                self.assertFalse(d.query_one("#keywarn").display)
                d.query_one("#configs", Checkbox).value = True; await pilot.pause()
                self.assertTrue(d.query_one("#keywarn").display)                    # key warning appears
                d.save(); await pilot.pause()
                self.assertEqual(out, []); self.assertIn("password is required", str(d.query_one("#err", Label).render()))
                d.query_one("#pw", Input).value = "long enough pw"; d.query_one("#pw2", Input).value = "different pw!!"
                d.save(); await pilot.pause(); self.assertEqual(out, [])
                d.query_one("#pw2", Input).value = "long enough pw"; d.save()
                self.assertTrue(out[0]["configs"]); self.assertEqual(out[0]["password"], "long enough pw")
        asyncio.run(go())

    def test_why_rows_and_history(self):
        """0.6: server never answers → "why?" lines (router ok, internet without VPN fails → cause), history entry."""
        import mazewalker as vpn_top, history
        from unittest import mock
        routes = '[{"dst":"default","gateway":"192.168.1.1","dev":"wlan0"},{"dst":"192.168.1.0/24","dev":"wlan0","scope":"link"}]'
        fake_run = lambda a, timeout=0: (0, routes) if a[:2] == ["ip", "-j"] else (1, "")
        p = {"name": "Split", "interface": "split1", "full_tunnel": False, "networks": ["192.168.1.0/24"],
             "endpoints": ["vpn.example.org:51820"], "checks": []}
        async def go():
            app = vpn_top.MazeWalker()
            async with app.run_test(size=(140, 40)) as pilot:
                with mock.patch.object(vpn_top, "wg_up", lambda i: True), mock.patch.object(vpn_top, "wg_handshake_age", lambda i: -1), \
                     mock.patch.object(vpn_top, "run", fake_run), mock.patch.object(vpn_top, "ping", lambda h: True), \
                     mock.patch.object(vpn_top, "tcp", lambda h, port, timeout=0: False), mock.patch.object(vpn_top, "wg_bytes", lambda i: (0, 900)):
                    rows = vpn_top.MazeWalker.wg_steps(app, p)
                subs = [r for r in rows if len(r) > 4]
                self.assertEqual([r[0] for r in subs], ["ok", "fail", "fail", "info"])   # router ok · internet fails · name doesn't resolve · key
                self.assertIn("public key: not known yet", subs[-1][1])                  # 0.8.3: profile from before
                self.assertTrue(any("Address clash" in r[1] for r in rows))           # café range = VPN range
                app.sel = "split1"; app._set_steps({"split1": rows})             # no pause: the real background check would overwrite it
                out = str(app.query_one("#detail-body").render())
                self.assertIn("Problem at step 1.", out); self.assertIn("cause: Internet without the VPN does NOT work", out)
                self.assertIn("└", out)
                self.assertEqual(history.load()["split1"][0]["step"], 1)
        asyncio.run(go())

    def test_sync_two_devices_through_the_window(self):
        """0.8 end to end: PC starts sync (gets 24 words), laptop joins with them → the VPN appears there
        as 'no config here'. Real git against a local bare repo, separate files per device."""
        import shutil, subprocess, mazewalker as M, profiles, sync
        if not shutil.which("git"):
            self.skipTest("git not installed")
        base = tempfile.mkdtemp(); remote = os.path.join(base, "sync.git")
        subprocess.run(["git", "init", "-q", "--bare", remote], check=True)
        def device(name):
            os.environ.update(MAZEWALKER_PROFILES=os.path.join(base, f"{name}.json"), MAZEWALKER_SYNC=os.path.join(base, f"{name}-sync.json"),
                              MAZEWALKER_SYNC_CACHE=os.path.join(base, f"{name}-cache"), MAZEWALKER_HISTORY=os.path.join(base, f"{name}-h.json"))
        async def wait_for(pilot, cond):
            for _ in range(100):
                await pilot.pause(0.05)
                if cond():
                    return True
            return False
        words = []
        async def pc():
            device("pc"); profiles.add({"name": "Office", "interface": "office", "type": "wireguard", "checks": ["NAS=10.0.0.5:445"]})
            app = M.MazeWalker()
            async with app.run_test(size=(140, 44)) as pilot:
                await pilot.press("s"); await pilot.pause()
                app.screen.query_one("#remote").value = remote
                await pilot.click("#new")
                self.assertTrue(await wait_for(pilot, lambda: isinstance(app.screen, M.WordsView) and bool(app.screen.query("#done"))),
                                "words screen never came")                     # wait for the button, not just the screen
                words.extend(app.screen.words); await pilot.click("#done")
                self.assertTrue(app.sync_state); self.assertIn("⇅", app.sync_msg)
        async def laptop():
            device("lap")
            app = M.MazeWalker()
            async with app.run_test(size=(140, 44)) as pilot:
                await pilot.press("s"); await pilot.pause()
                app.screen.query_one("#remote").value = remote
                app.screen.query_one("#words").text = " ".join(w[:4] for w in words)     # 4 letters per word is enough
                await pilot.click("#join")
                self.assertTrue(await wait_for(pilot, lambda: bool(app.sync_state)), "join didn't finish")
                await pilot.pause(0.2)
                p = profiles.load()[0]
                self.assertEqual((p["name"], p["config_here"], p["checks"]), ("Office", False, ["NAS=10.0.0.5:445"]))
                self.assertEqual(app.conn_state("office")[0], "no config here")
                self.assertEqual(app.wg_steps(p)[0][1], "No config on this device yet")
        async def pc_removes():
            """x on the PC must reach the laptop (the removal note lives in sync.json, not in the window's memory)."""
            device("pc"); app = M.MazeWalker()
            async with app.run_test(size=(140, 44)) as pilot:
                await pilot.pause(0.3)
                sync.remember_delete("office"); profiles.remove("office")
                rep, err = app.sync_core(False)
                self.assertIsNone(err); self.assertTrue(rep["pushed"])
                self.assertEqual(sync.load_state().get("deleted"), {})
        async def laptop_gets_removal():
            device("lap"); app = M.MazeWalker()
            async with app.run_test(size=(140, 44)) as pilot:
                await pilot.pause(0.5)                                           # the automatic sync at start may get it first
                rep, err = app.sync_core(False)
                self.assertIsNone(err)
                self.assertEqual(profiles.load(), [])                              # no config there → off the list
                self.assertNotIn("office", [p["interface"] for p in app.profiles])
        from unittest import mock
        with mock.patch.dict(os.environ):                                        # device switches stay inside this test
            asyncio.run(pc()); self.assertEqual(len(words), 24)
            asyncio.run(laptop())
            asyncio.run(pc_removes())
            asyncio.run(laptop_gets_removal())
        self.assertEqual(oct(os.stat(os.path.join(base, "lap-sync.json")).st_mode & 0o777), "0o600")

    def test_resolvconf_check(self):
        """0.8.1: config with DNS + no resolvconf on this system → ✗ before switching on, with the fix."""
        import mazewalker as M
        from unittest import mock
        p = {"name": "Office", "interface": "office", "dns": ["10.9.0.1"]}
        with mock.patch.object(M.system, "has_resolvconf", lambda: False), mock.patch.object(M.system, "install_hint", lambda t: ""):
            r = M.resolvconf_rows(p)
        self.assertEqual(r[0][0], "fail"); self.assertIn("resolvconf", r[0][1]); self.assertIn("openresolv", r[0][3])
        with mock.patch.object(M.system, "has_resolvconf", lambda: True):
            self.assertEqual(M.resolvconf_rows(p), [])
        self.assertEqual(M.resolvconf_rows({"interface": "x", "dns": []}), [])

    def test_home_connect(self):
        """0.8.2 (field 17.12.2026, laptop): registered device → bare 'tailscale up'; the error is not a registration."""
        import mazewalker as M
        h = {"login_server": "https://hs.example.org", "up_flags": "--accept-routes"}
        self.assertEqual(M.home_up_args(h, "Stopped"), [M.TS, "up"])
        self.assertEqual(M.home_up_args(h, "NeedsLogin"), [M.TS, "up", "--login-server", "https://hs.example.org", "--accept-routes"])
        self.assertEqual(M.home_up_args({"login_server": "", "up_flags": ""}, None), [M.TS, "up"])
        err = ("Error: changing settings via 'tailscale up' requires mentioning all\nnon-default flags. To proceed, either re-run your command with --reset or\n"
               "use the command below to explicitly mention the current value of\nall non-default settings:\n\n"
               "\ttailscale up --accept-routes --accept-dns=false --login-server=https://hs.example.org\n")
        self.assertEqual(M.ts_outcome(1, err), "flags")                       # was shown as "Register this device"
        self.assertEqual(M.ts_outcome(0, "\nTo authenticate, visit:\n\n\thttps://hs.example.org/register/nodekey:ab12\n"), "register")
        self.assertEqual(M.ts_outcome(0, ""), "ok")
        self.assertEqual(M.ts_outcome(1, "Access denied: prefs write access denied"), "denied")
        self.assertEqual(M.ts_outcome(1, "something else"), "failed")

    def test_network_targets_shown(self):
        """0.8.3: a target that is a network (entered before) gets its own clear ✗, not 'not reachable'."""
        import mazewalker as M
        app = M.MazeWalker.__new__(M.MazeWalker)
        rows = app.target_rows({"checks": ["Router=192.168.9.0/24", "All=0.0.0.0/24", "R=192.168.9.1"]})
        self.assertEqual(len(rows), 2); self.assertIn("is a network, not a device", rows[0][1])

    def test_knock_target(self):
        import mazewalker as vpn_top
        self.assertEqual(vpn_top.knock_target({"full_tunnel": True}), "1.1.1.1")
        self.assertEqual(vpn_top.knock_target({"checks": ["gw=192.168.6.1"]}), "192.168.6.1")
        self.assertEqual(vpn_top.knock_target({"checks": ["nas=10.0.0.5:445"]}), "10.0.0.5")
        self.assertEqual(vpn_top.knock_target({"networks": ["192.168.6.0/24"]}), "192.168.6.1")

if __name__ == "__main__":
    unittest.main()
