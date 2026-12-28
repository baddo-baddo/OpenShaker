"""Packets sent to HaptiConnect for the A/B comparison: gear byte and the raw-packet layout."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import struct                                                                        # noqa: E402

from openshaker.forward import FMT, forza_gear_byte, horizon_from_raw, pack, pack_forza, pack_outgauge   # noqa: E402
from openshaker.sources.forza import ForzaSource                                     # noqa: E402
from openshaker.telemetry import Telemetry                                           # noqa: E402


def frame(**kw) -> Telemetry:
    base = dict(active=True, engine_running=True, rpm=5100.0, max_rpm=7600.0, idle_rpm=900.0, gear=4,
                speed=31.0, throttle=0.8, brake=0.1, accel_lat=2.0, accel_long=-3.0, accel_vert=0.5,
                slip_ratio=[0.1, 0.1, 2.0, 2.0], slip_angle=[0.3] * 4, susp_travel=[0.4, 0.5, 0.6, 0.7],
                rumble_strip=[False, True, False, True], surface_rumble=[2.1, 0.0, 1.7, 0.0], cylinders=8)
    base.update(kw)
    return Telemetry(**base)


class GearByteTests(unittest.TestCase):
    def test_neutral_is_not_sent_as_reverse(self):
        self.assertEqual(forza_gear_byte(-1), 0)          # reverse
        self.assertEqual(forza_gear_byte(0), 11)          # neutral
        self.assertEqual(forza_gear_byte(11), 11)         # neutral as the 2026-09-10 logs stored it
        self.assertEqual(forza_gear_byte(12), 11)
        for g in range(1, 11):
            self.assertEqual(forza_gear_byte(g), g)

    def test_every_gear_round_trips_through_the_parser(self):
        parser = ForzaSource(port=0)
        for kind in ("horizon", "motorsport"):
            for g in (-1, 0, 1, 5, 10):
                self.assertEqual(parser.parse(pack_forza(frame(gear=g), kind)).gear, g, (kind, g))
            self.assertEqual(parser.parse(pack_forza(frame(gear=11), kind)).gear, 0)    # old-log neutral


class RawPacketTests(unittest.TestCase):
    def test_motorsport_packet_becomes_the_same_frame_in_horizon_layout(self):
        parser = ForzaSource(port=0)
        for g in (-1, 0, 3):
            ms = pack_forza(frame(gear=g), "motorsport")
            self.assertEqual(len(ms), 331)
            hz = horizon_from_raw(ms)
            self.assertEqual(len(hz), 324)
            a, b = parser.parse(ms), parser.parse(hz)
            self.assertEqual(a, b)                          # dataclass equality: every field
            self.assertEqual(hz[244 + 71:244 + 76], ms[232 + 71:232 + 76])     # pedals and gear byte
            self.assertEqual(hz[232:244], bytes(12))

    def test_horizon_packets_pass_unchanged_and_sled_is_refused(self):
        hz = pack_forza(frame(), "horizon")
        self.assertEqual(horizon_from_raw(hz), hz)
        self.assertIsNone(horizon_from_raw(pack_forza(frame(), "motorsport")[:232]))
        self.assertIsNone(horizon_from_raw(b"\x00" * 100))

    def test_raw_format_sends_the_stored_packet(self):
        t = frame()
        t.raw = pack_forza(t, "horizon")
        self.assertEqual(pack(t, "raw"), t.raw)
        with self.assertRaises(ValueError):
            pack(frame(), "raw")

    def test_kerb_values_above_one_survive(self):
        t = ForzaSource(port=0).parse(horizon_from_raw(pack_forza(frame(), "motorsport")))
        self.assertAlmostEqual(t.surface_rumble[0], 2.1, places=5)
        self.assertEqual(t.cylinders, 8)



class BeamNGModPacketTests(unittest.TestCase):
    """What HaptiConnect's BeamNG plugin must be sent for a reference recording: the values its own mod writes
    (the game's sensors in m/s^2, +x left, +y rearward, +z up, gravity included)."""

    @staticmethod
    def g(t: Telemetry, **kw):
        fields = struct.unpack(FMT, pack_outgauge(t, **kw))
        lat, lon, vert, vert2 = fields[-5:-1]
        return lon, lat, vert, vert2

    @staticmethod
    def plugin(lon, lat, vert, vert2):
        """The numbers the plugin's parser makes of them."""
        s = -1.0 if vert2 > 0 else 1.0
        return -0.1 * lon, -0.1 * lat, -0.1 * (9.80665 + s * vert)

    def test_the_mods_values_per_manoeuvre(self):
        rest = frame(accel_long=0.0, accel_lat=0.0, accel_vert=0.0)
        for name, t, want in (
                ("at rest", rest, (0.0, 0.0, -9.80665)),
                ("speeding up at 3", frame(accel_long=3.0, accel_lat=0.0, accel_vert=0.0), (-3.0, 0.0, -9.80665)),
                ("braking at 8", frame(accel_long=-8.0, accel_lat=0.0, accel_vert=0.0), (8.0, 0.0, -9.80665)),
                ("to the left at 5", frame(accel_long=0.0, accel_lat=-5.0, accel_vert=0.0), (0.0, 5.0, -9.80665))):
            lon, lat, vert, vert2 = self.g(t, mod_signs=True)
            for got, exp in zip((lon, lat, vert), want):
                self.assertAlmostEqual(got, exp, places=4, msg=name)
            self.assertAlmostEqual(vert2, vert, places=6, msg=name)

    def test_the_plugin_then_hears_forward_positive_and_no_bed_at_rest(self):
        a_long, a_lat, v_vert = self.plugin(*self.g(frame(accel_long=3.0, accel_lat=2.0, accel_vert=0.0), mod_signs=True))
        self.assertAlmostEqual(a_long, 0.3, places=5)          # speeding up: the 0.8 clamp, the rear collision pair
        self.assertAlmostEqual(a_lat, 0.2, places=5)           # this app's +lat is rightward, as the plugin's is
        self.assertAlmostEqual(v_vert, 0.0, places=5)          # nothing vertical at rest: no suspension level
        _, _, bump = self.plugin(*self.g(frame(accel_vert=4.0), mod_signs=True))
        self.assertAlmostEqual(abs(bump), 0.4, places=5)
        _, _, second = self.plugin(*self.g(frame(accel_vert=0.0, accel_vert2=4.0), mod_signs=True))
        self.assertAlmostEqual(second, 0.0, places=5)          # the smoothed channel only picks the sign

    def test_the_old_convention_gave_a_constant_bed_and_reversed_signs(self):
        a_long, a_lat, v_vert = self.plugin(*self.g(frame(accel_long=3.0, accel_lat=2.0, accel_vert=0.0)))
        self.assertAlmostEqual(a_long, -0.3, places=5)
        self.assertAlmostEqual(v_vert, -0.980665, places=5)    # what every reference before 2026-10-11 holds

    def test_the_beamng_plugin_is_fed_the_mods_convention(self):
        from openshaker.calibrate import PLUGINS
        self.assertEqual(PLUGINS["beamng"]["fmt"], "outgauge_mod")
        t = frame(accel_long=3.0)
        self.assertEqual(pack(t, "outgauge_mod"), pack_outgauge(t, mod_signs=True))
        self.assertEqual(pack(t, "outgauge"), pack_outgauge(t))


if __name__ == "__main__":
    unittest.main()
