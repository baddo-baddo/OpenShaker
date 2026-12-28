"""The window keeps a sensible width: long status and source lines wrap instead of widening it (with
Trackmania's "waiting for Openplanet Data Sender ..." line the window used to open about 1480 px wide)."""
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fakes import close_window, fake_registry, no_optional_outputs, tk_root    # noqa: E402
from openshaker import config, gui                                           # noqa: E402
from test_haptics_switch import FakeRuntime                                  # noqa: E402

LONG_TM = ("waiting for Openplanet Data Sender on 127.0.0.1:28765 (start Trackmania with Openplanet and the "
           "Data Sender plugin)")


def source(name, status):
    return {"name": name, "status": status, "fps": 0.0, "error": False, "phase": ""}


class LongLinesRuntime(FakeRuntime):
    """The longest lines the window shows in everyday use."""

    def status(self):
        st = super().status()
        st.update(device="Speakers (2- ButtKicker PRO) [Windows WASAPI]", latency_ms=20.0, game="Forza Horizon 5",
                  profile="profiles/forza_horizon/profile.json",
                  sources=[source("forza", "listening on UDP 5555"), source("beamng", "listening on UDP 4444"),
                           source("ace", "waiting for an Assetto Corsa game"), source("trackmania", LONG_TM)])
        return st


class WindowWidthTests(unittest.TestCase):
    def setUp(self):
        fake_registry(self)
        no_optional_outputs(self)
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.addCleanup(setattr, gui, "Runtime", gui.Runtime)
        gui.Runtime = LongLinesRuntime
        FakeRuntime.made, FakeRuntime.fail = [], False

    def window(self):
        root = tk_root(offscreen=True)                    # mapped where nobody sees it: real sizes
        self.addCleanup(close_window, root)
        path = self.dir / "config.json"
        app = gui.App(root, config.load(path), str(path), start_haptics=True, use_tray=False, ask_startup=False)
        app._start_at_launch()
        app._refresh()
        for _ in range(5):
            root.update()
        return root, app

    def test_long_lines_wrap_instead_of_widening_the_window(self):
        root, app = self.window()
        self.assertEqual(app.sources_var.get().splitlines(),
                         ["Forza (UDP): listening on UDP 5555", "BeamNG (UDP): listening on UDP 4444",
                          "Assetto Corsa (shared memory): waiting for an Assetto Corsa game", f"Trackmania (Openplanet): {LONG_TM}"],
                         "one game per line")
        self.assertTrue(app.status_var.get().startswith("Running: "), app.status_var.get())
        self.assertLess(root.winfo_reqwidth(), 1000, "the long Trackmania line no longer sets the width")
        for label in (app.status_label, app.sources_label):
            self.assertLessEqual(label.winfo_reqwidth(), root.winfo_reqwidth())

    def test_the_wrap_follows_the_window_width(self):
        root, app = self.window()
        narrow = int(str(app.sources_label.cget("wraplength")))
        self.assertGreaterEqual(narrow, gui.WRAP_MIN)
        root.geometry(f"{root.winfo_reqwidth() + 500}x{root.winfo_reqheight()}")
        for _ in range(5):
            root.update()
        wide = int(str(app.sources_label.cget("wraplength")))
        self.assertGreater(wide, narrow, "a wider window wraps later")
        self.assertEqual(wide, int(str(app.status_label.cget("wraplength"))))


class PlayingRuntime(LongLinesRuntime):
    """A game is playing: its preset, its name and an output level."""

    preset, game = "forza_horizon5", "Forza Horizon 5"

    def status(self):
        st = super().status()
        st.update(preset=PlayingRuntime.preset, game=PlayingRuntime.game, peak_db=-12.34)
        return st


class OneNameTests(unittest.TestCase):
    """One thing has one name in the window and in the tray (2026-12-21): the tray named the preset by its
    profile folder and the level in another unit, the message gave the game's name twice, and the reader
    of all three Assetto Corsa games was labelled with one of them."""

    window = WindowWidthTests.window

    def setUp(self):
        WindowWidthTests.setUp(self)
        gui.Runtime = PlayingRuntime
        PlayingRuntime.preset, PlayingRuntime.game = "forza_horizon5", "Forza Horizon 5"

    def test_the_message_names_the_game_only_where_it_is_not_the_presets_name(self):
        root, app = self.window()
        self.assertEqual(app.msg_var.get(), "Forza Horizon 5 preset is active.")
        PlayingRuntime.preset, PlayingRuntime.game = "forza", "Forza (Sled)"
        app._refresh()
        self.assertEqual(app.msg_var.get(), "Forza Motorsport preset is active (Forza (Sled)).")

    def test_the_level_has_the_same_unit_in_the_window_and_the_tray(self):
        root, app = self.window()
        self.assertEqual(app.level_var.get(), "-12.3 dBFS")
        shown = []
        app.tray = types.SimpleNamespace(active=True, refresh=lambda title, running, lines: shown.append(lines))
        try:
            app._refresh_tray(force=True)
        finally:
            app.tray = None
        self.assertIn("Output: -12.3 dBFS", shown[-1])

    def test_the_tray_names_the_preset_as_the_preset_list_does(self):
        root, app = self.window()
        shown = []
        app.tray = types.SimpleNamespace(active=True, refresh=lambda title, running, lines: shown.append(lines))
        try:
            app._refresh_tray(force=True)
        finally:
            app.tray = None
        self.assertIn("Preset: Forza Horizon 5", shown[-1])
        self.assertEqual([line for line in shown[-1] if "forza_horizon" in line or "Profile" in line], [],
                         "no folder name, and the word the window uses")
        self.assertEqual(app._preset_label({"preset": None, "profile": "somewhere/my_car/profile.json"}), "my_car",
                         "a profile that is no preset keeps its folder's name")
        self.assertEqual(app._preset_label({"preset": None, "profile": None}), "defaults")

    def test_the_assetto_corsa_reader_is_not_named_after_one_game(self):
        from openshaker.sources import ace
        self.assertEqual(gui.SOURCE_LABELS["ace"], "Assetto Corsa (shared memory)")
        self.assertEqual(set(ace.KIND_STATUS.values()),
                         {"Assetto Corsa EVO", "Assetto Corsa Competizione", "Assetto Corsa"},
                         "once a game is found, the line names that game")


if __name__ == "__main__":
    unittest.main()
