"""One reader, three games: Assetto Corsa EVO, Competizione (EVO's layout) and the original (basic)."""
import mmap
import os
import struct
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from openshaker import config                                               # noqa: E402
from openshaker.runtime import Runtime                                      # noqa: E402
from openshaker.sources.ace import OFF, PHYSICS_BYTES, STATIC_MAX_RPM, ACESource   # noqa: E402
from fakes import named_page                                                # noqa: E402


def page(packet_id: int, max_rpm: int = 0, slip: float = 0.0) -> bytes:
    data = bytearray(PHYSICS_BYTES)
    struct.pack_into("<i", data, OFF["packetId"], packet_id)
    struct.pack_into("<2i", data, OFF["gear"], 3, 5000)
    struct.pack_into("<f", data, OFF["speedKmh"], 72.0)
    struct.pack_into("<i", data, OFF["currentMaxRpm"], max_rpm)
    struct.pack_into("<4f", data, OFF["slipRatio"], slip, slip, slip, slip)
    struct.pack_into("<i", data, OFF["isEngineRunning"], 1 if max_rpm else 0)
    return bytes(data)


class FamilyTests(unittest.TestCase):
    def drive(self, tag: str, physics: bytes, static_rpm: int = 0):
        """A source attached to the test's own mappings (never the game's); its first frame."""
        names = {k: f"Local\\{tag}_{k}_ostest_{os.getpid()}" for k in ("physics", "static")}
        maps = {k: named_page(self, n) for k, n in names.items()}
        maps["physics"].write(physics)
        maps["static"].seek(STATIC_MAX_RPM)
        maps["static"].write(struct.pack("<i", static_rpm))
        frames = []
        src = ACESource(poll_hz=500, physics_names=(names["physics"],), graphics_names=("Local\\none_ostest",),
                        static_names=(names["static"],))
        src.listeners.append(frames.append)
        src.start()
        self.addCleanup(src.stop)
        deadline = time.time() + 3.0
        while not frames and time.time() < deadline:
            time.sleep(0.02)
        self.assertTrue(frames, f"source never attached: {src.status} {src.error}")
        return src, frames[0]

    def test_competizione_is_recognised_and_gets_the_full_layout(self):
        src, tele = self.drive("acpmf", page(1, max_rpm=7400, slip=0.2))
        self.assertEqual(src.kind, "acc")
        self.assertEqual(tele.max_rpm, 7400.0)
        self.assertGreater(tele.slip_ratio[0], 0.9, "slip ratios are read, on EVO's scale")
        self.assertIn("Competizione", src.status)

    def test_the_original_gets_basic_effects_and_its_rev_limit_from_the_static_page(self):
        src, tele = self.drive("acpmf", page(1), static_rpm=8250)
        self.assertEqual(src.kind, "ac")
        self.assertEqual(tele.max_rpm, 8250.0)
        self.assertEqual(tele.slip_ratio, [0.0] * 4)
        self.assertTrue(tele.engine_running)
        src2, tele2 = self.drive("acpmf_b", page(1), static_rpm=0)       # no static page value: the fallback
        self.assertEqual(tele2.max_rpm, 6000.0)

    def test_evo_stays_evo(self):
        src, _tele = self.drive("acevo_pmf", page(1, max_rpm=9000))
        self.assertEqual(src.kind, "evo")

    def test_each_game_has_its_own_preset_on_evos_profile(self):
        cfg = config.load(Path(tempfile.mkdtemp()) / "config.json")
        for kind, key, label in (("evo", "ace", "Assetto Corsa EVO"), ("acc", "acc", "Assetto Corsa Competizione"),
                                 ("ac", "assetto_corsa", "Assetto Corsa")):
            with self.subTest(kind):
                switched = []
                source = types.SimpleNamespace(name="ace", kind=kind)
                rt = types.SimpleNamespace(
                    manual_profile=False, cfg=cfg, profiles=dict(cfg["profiles"]), sources=[source],
                    active_profile="", game_label="",
                    engine=types.SimpleNamespace(current=types.SimpleNamespace(source="ace")),
                    _label=Runtime._label, _horizon_key=lambda: "forza_horizon5",
                    switch_profile=lambda path, preset=None: switched.append((Path(path).parent.name, preset)))
                Runtime._auto_profile(rt)
                self.assertEqual(switched, [("ace", key)])
                self.assertEqual(rt.game_label, label)


if __name__ == "__main__":
    unittest.main()
