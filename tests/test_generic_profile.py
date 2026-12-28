"""A game that has no profile of its own plays with the generic, untuned one (profiles/generic)."""
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from openshaker import config                          # noqa: E402
from openshaker.runtime import Runtime                 # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


class GenericProfileTests(unittest.TestCase):
    def setUp(self):
        self.cfg = config.load(Path(tempfile.mkdtemp()) / "config.json")

    def runtime(self, source: str):
        """Just what Runtime._auto_profile reads, with the switch recorded instead of made."""
        switched = []
        rt = types.SimpleNamespace(
            manual_profile=False, cfg=self.cfg, profiles=dict(self.cfg["profiles"]), sources=[], active_profile="",
            game_label="", engine=types.SimpleNamespace(current=types.SimpleNamespace(source=source)),
            _label=lambda tele, sources: source, _horizon_key=lambda: "forza_horizon5",
            switch_profile=lambda path, preset=None: switched.append((Path(path).parent.name, preset)))
        Runtime._auto_profile(rt)
        return rt, switched

    def test_an_unknown_game_gets_the_generic_profile_and_its_own_preset(self):
        rt, switched = self.runtime("some_new_game")
        self.assertEqual(switched, [("generic", config.GENERIC_KEY)])
        self.assertEqual(rt.game_label, "Other games (untuned)")

    def test_a_known_game_keeps_its_own_profile(self):
        self.assertEqual(self.runtime("beamng")[1], [("beamng", "beamng")])

    def test_it_is_a_preset_like_the_others_and_says_it_is_untuned(self):
        presets = {p["key"]: p["label"] for p in config.list_presets(self.cfg)}
        self.assertEqual(presets[config.GENERIC_KEY], "Other games (untuned)")
        data = json.loads((ROOT / "profiles" / "generic" / "profile.json").read_text(encoding="utf-8"))
        self.assertIs(data["meta"]["tuned"], False)
        tuned = json.loads((ROOT / "profiles" / "forza_motorsport" / "profile.json").read_text(encoding="utf-8"))
        self.assertEqual(data["effects"], tuned["effects"], "the best-validated laws, until a game has its own")


if __name__ == "__main__":
    unittest.main()
