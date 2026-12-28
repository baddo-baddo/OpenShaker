"""Direct oscillator voice model (openshaker/exact.py), effect by effect against its rules. It is the
default for the games it knows; with exact.enabled false the engine never touches it."""
import math
import struct
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from openshaker import config, exact                                        # noqa: E402
from openshaker.engine import HapticEngine, PeakLimiter                     # noqa: E402
from openshaker.exact import SINE, SQUARE, TRIANGLE, ExactModel, Voice, gain_of, level_db   # noqa: E402
from openshaker.telemetry import Telemetry                                  # noqa: E402

SR = 48000


def forza(**kw) -> Telemetry:
    raw = bytearray(324)
    struct.pack_into("<4f", raw, 100, *kw.pop("wheels", (50.0, 50.0, 50.0, 50.0)))
    t = Telemetry(source="forza", active=True, rpm=3000.0, max_rpm=8000.0, gear=3, speed=30.0, raw=bytes(raw))
    for k, v in kw.items():
        setattr(t, k, v)
    return t


def freq_of(y: np.ndarray) -> float:
    """The dominant frequency of one second of signal."""
    return float(np.argmax(np.abs(np.fft.rfft(y))))


class LawTests(unittest.TestCase):
    def test_the_level_law_is_linear_in_db(self):
        self.assertAlmostEqual(level_db(1.0, -28.0), -28.0)           # x = 1 plays at the base level
        self.assertAlmostEqual(level_db(0.0, -28.0), -72.0)
        self.assertAlmostEqual(level_db(0.5, -28.0), -50.0)
        self.assertAlmostEqual(level_db(1.0, -28.0, strength=1.0), 2 * -28.0 + 72.0)
        self.assertEqual(gain_of(-96.0), 0.0)
        self.assertAlmostEqual(gain_of(-20.0), 0.1)
        self.assertEqual(exact.strength_from_trim(1.0), 0.5, "100 % is the model's default strength")
        self.assertEqual(exact.strength_from_trim(2.0), 1.0)

    def test_the_shaping_helpers(self):
        self.assertAlmostEqual(exact.ease_in_out_cubic(0.25), 4 * 0.25 ** 3)
        self.assertAlmostEqual(exact.ease_in_out_cubic(0.75), 1 - (2 - 1.5) ** 3 / 2)
        self.assertAlmostEqual(exact.ease_out_circ(0.5), math.sqrt(0.75))
        self.assertTrue(math.isnan(exact.ease_out_circ(2.5)), "undefined past 2")
        hold = exact.Hold()
        self.assertEqual(hold(1.0), 1.0)                              # instant attack
        self.assertAlmostEqual(hold(0.0), 1 - 0.239)                  # exponential release per frame


class VoiceTests(unittest.TestCase):
    def voice(self, wave, param, position=1):
        v = Voice(SR, wave, position, param)
        v.set(db=0.0)
        v.start()
        return v

    def test_sine_sounds_at_p_and_square_and_triangle_at_half_p(self):
        self.assertEqual(freq_of(self.voice(SINE, 50.0).render(SR)), 50.0)
        self.assertEqual(freq_of(self.voice(SQUARE, 82.6 * 2).render(SR)), 83.0)       # 82.6 Hz, nearest bin
        self.assertEqual(freq_of(self.voice(SQUARE, 60.0).render(SR)), 30.0)
        self.assertIn(freq_of(self.voice(TRIANGLE, 109.0).render(SR)), (54.0, 55.0))   # 54.5 Hz: between two bins

    def test_waveforms_are_full_scale_and_square_starts_high(self):
        square = self.voice(SQUARE, 60.0).render(SR)
        self.assertEqual(set(np.unique(square)), {-1.0, 1.0})
        self.assertEqual(square[0], 1.0)
        triangle = self.voice(TRIANGLE, 109.0).render(SR)
        self.assertAlmostEqual(float(np.max(np.abs(triangle))), 1.0, places=2)
        self.assertAlmostEqual(float(triangle[1] - triangle[0]), 2 * 109.0 / SR)

    def test_stop_keeps_the_phase_and_a_new_voice_is_silent(self):
        v = self.voice(SINE, 50.0)
        whole = self.voice(SINE, 50.0).render(960)
        first = v.render(480)
        v.stop()
        self.assertIsNone(v.render(480))
        v.start()
        np.testing.assert_allclose(np.concatenate((first, v.render(480))), whole, atol=1e-9)
        self.assertIsNone(Voice(SR).render(480), "created stopped")

    def test_play_for_runs_that_long_then_goes_silent(self):
        v = self.voice(SQUARE, 100.0)
        v.play_for(80.0)
        y = np.concatenate((v.render(4800), np.zeros(0)))
        self.assertEqual(int(np.count_nonzero(y)), int(0.080 * SR))
        self.assertFalse(v.running)

    def test_the_mono_sum_adds_the_corners_a_voice_feeds(self):
        for position, corners in ((1, 1), (5, 2), (9, 4)):
            self.assertAlmostEqual(float(np.max(self.voice(SINE, 50.0, position).render(SR))), corners, places=3)


class ForzaTests(unittest.TestCase):
    def model(self, **cfg):
        return ExactModel(SR, "forza", cfg, rand01=lambda: 0.5)

    def test_rpm_is_one_sine_at_rpm_over_60_with_a_constant_level(self):
        m = self.model()
        m.update(forza(rpm=4200.0), None, 0.0)
        self.assertTrue(m.rpm_a.running)
        self.assertAlmostEqual(m.rpm_a.param, 70.0)
        self.assertAlmostEqual(m.rpm_a.gain, gain_of(-28.0))
        self.assertFalse(m.rpm_b.running, "no second voice in Forza")
        m.update(forza(rpm=250.0), None, 0.0)
        self.assertFalse(m.rpm_a.running, "below 300 rpm it is stopped")
        m.update(forza(rpm=7000.0, max_rpm=30000.0), None, 0.0)       # 0.85 * 30000 = 25500: N = 3
        self.assertAlmostEqual(m.rpm_a.param, 7000.0 / 3 / 60)

    def test_the_rev_limiter_voice_joins_at_99_percent(self):
        m = self.model()
        m.update(forza(rpm=0.99 * 0.85 * 8000.0), None, 0.0)
        self.assertTrue(m.rpm_c.running)
        self.assertAlmostEqual(m.rpm_c.param, (0.85 * 8000.0 / 60) / 2)
        m.update(forza(rpm=5000.0), None, 0.0)
        self.assertFalse(m.rpm_c.running)

    def test_a_gear_change_plays_an_80_ms_square_at_rpm_over_120(self):
        m = self.model()
        m.update(forza(gear=3), None, 0.0)                               # from the starting gear 0
        self.assertTrue(m.shift.running)
        self.assertAlmostEqual(m.shift.param, 3000.0 / 60)
        self.assertEqual(m.shift.remaining, int(0.080 * SR))
        self.assertAlmostEqual(m.shift.gain, gain_of(-22.0))
        m.shift.render(SR)
        m.update(forza(gear=3), None, 0.0)
        self.assertFalse(m.shift.running, "no change, no pulse")
        m.update(forza(gear=0), None, 0.0)
        self.assertTrue(m.shift.running, "Forza fires into gear 0 too")

    def test_the_shift_indicator_is_a_70_hz_sine_near_the_limit(self):
        m = self.model()
        m.update(forza(rpm=0.99 * 0.85 * 8000.0 + 1, gear=2), None, 0.0)
        self.assertTrue(m.indicator.running)
        self.assertEqual(m.indicator.param, 70.0)
        self.assertAlmostEqual(m.indicator.gain, gain_of(-20.0))
        m.update(forza(rpm=6000.0, gear=2), None, 0.0)
        self.assertFalse(m.indicator.running)
        m.update(forza(rpm=7900.0, gear=0), None, 0.0)
        self.assertFalse(m.indicator.running, "not in neutral or reverse")

    def test_rumble_strips_play_per_wheel_at_speed_over_0_8(self):
        m = self.model()
        m.update(forza(speed=40.0, rumble_strip=[True, False, False, True]), None, 0.0)
        self.assertEqual([v.running for v in m.strips], [True, False, False, True])
        self.assertAlmostEqual(m.strips[0].param, 50.0)
        self.assertAlmostEqual(m.strips[0].gain, gain_of(-12.0))
        m.update(forza(speed=0.0, rumble_strip=[True] * 4), None, 0.0)
        self.assertFalse(any(v.running for v in m.strips))

    def test_suspension_follows_travel_velocity_and_stops_at_rest(self):
        m = self.model()
        a = forza(susp_travel_m=[0.0] * 4, packet_ms=1000)
        b = forza(susp_travel_m=[0.0015, 0.0, 0.0, 0.006], packet_ms=1010)      # 0.15 and 0.6 m/s over 10 ms
        m.update(a, None, 0.0)
        self.assertFalse(m.susp[0].running)
        m.update(b, a, 0.5)                                              # dt comes from the packet clock
        self.assertAlmostEqual(m.susp[0].gain, gain_of(level_db(exact.ease_in_out_cubic(0.5), -22.0)))
        self.assertAlmostEqual(m.susp[3].gain, gain_of(-22.0), msg="clamped at the limit 0.3")
        self.assertEqual(m.susp[0].param, 82.6)
        m.update(forza(susp_travel_m=b.susp_travel_m, packet_ms=1020), b, 0.0)
        self.assertFalse(m.susp[0].running, "at rest the voice stops instead of droning")

    def test_wheel_slip_is_a_triangle_scaled_by_the_combined_slip(self):
        m = self.model()
        m.update(forza(combined_slip=[0.5, 0.0, 2.0, 0.0]), None, 0.0)
        self.assertAlmostEqual(m.slip[0].gain, gain_of(level_db(0.5, -18.0)))
        self.assertFalse(m.slip[1].running)
        self.assertAlmostEqual(m.slip[2].gain, gain_of(-18.0), msg="clamped at 1")
        self.assertEqual((m.slip[0].wave, m.slip[0].param), (TRIANGLE, 109.0))

    def test_wheel_lock_needs_brake_speed_and_a_slow_wheel(self):
        m = self.model()
        m.update(forza(brake=1.0, wheels=(10.0, 60.0, 60.0, 60.0)), None, 0.0)     # mean 47.5
        self.assertTrue(m.lock[0].running)
        self.assertAlmostEqual(m.lock[0].gain, gain_of(level_db(1 - 10.0 / 47.5, -22.0)))
        self.assertFalse(m.lock[1].running, "that wheel still turns")
        m.update(forza(brake=0.0, wheels=(10.0, 60.0, 60.0, 60.0)), None, 0.0)
        self.assertFalse(m.lock[0].running, "no brake")
        m.update(forza(brake=1.0, wheels=(2.0, 20.0, 20.0, 20.0)), None, 0.0)      # mean 15.5 <= 16
        self.assertFalse(m.lock[0].running, "too slow")

    def test_acceleration_is_a_random_tone_between_48_and_72_hz(self):
        m = self.model()
        m.update(forza(accel_long=-4.0 * 9.81, accel_lat=0.0), None, 0.0)          # full braking clamp
        self.assertAlmostEqual(m.accel.param, 60.0)                               # rand01 = 0.5
        self.assertAlmostEqual(m.accel.gain, gain_of(level_db(1 / math.sqrt(2), -16.0)))
        m.update(forza(accel_long=0.0, accel_lat=0.0), None, 0.0)
        self.assertFalse(m.accel.running)
        n = min(0.75, 1.5) / 1.5                                                  # throttle side: clamp 1.5, pre-shaped
        want = exact.ease_in_out_cubic(exact.ease_out_circ(n)) / math.sqrt(2)
        m.update(forza(accel_long=0.75 * 9.81), None, 0.0)
        self.assertAlmostEqual(m.accel.gain, gain_of(level_db(want, -16.0)))

    def test_collision_plays_the_jerk_on_the_side_of_the_acceleration(self):
        m = self.model()
        a = forza(accel_long=1.0, accel_lat=0.0, packet_ms=1000)
        b = forza(accel_long=-20.0, accel_lat=3.0, packet_ms=1016)
        m.update(a, None, 0.0)
        self.assertTrue(m.coll[8].running, "positive longitudinal")
        self.assertEqual(m.coll[8].gain, gain_of(-72.0), "no jerk yet: -72 dB")
        m.update(b, a, 0.0)
        jerk = abs(-20.0 - 1.0) * 9.81 / 0.016
        self.assertTrue(m.coll[7].running and not m.coll[8].running)
        self.assertAlmostEqual(m.coll[7].gain, gain_of(level_db(exact.ease_in_out_cubic(min(jerk, 5000) / 5000), -16.0)))
        self.assertTrue(m.coll[6].running and not m.coll[5].running, "positive lateral")
        self.assertEqual(m.coll[7].param, 60.0)

    def test_not_driving_stops_everything_and_switches_and_strengths_apply(self):
        m = self.model(engine={"enabled": False}, gear_shift={"trim": 2.0})
        m.update(forza(), None, 0.0)
        self.assertFalse(m.rpm_a.running, "switched off")
        self.assertAlmostEqual(m.shift.gain, gain_of(2 * -22.0 + 72.0), msg="200 % is S = 1")
        m.update(forza(active=False), None, 0.0)
        self.assertFalse(any(v.running for v in m.voices()))

    def test_the_live_levels_say_how_hard_each_effect_is_driven(self):
        m = self.model()
        self.assertEqual(set(m.levels), m.covered, "one live level per effect the model plays, by this app's names")
        a = forza(susp_travel_m=[0.0] * 4, packet_ms=1000)
        b = forza(susp_travel_m=[0.0015, 0.0, 0.0, 0.0], packet_ms=1010)        # 0.15 m/s: half the limit
        m.update(a, None, 0.0)
        m.render(480)
        self.assertEqual(m.levels["engine"], 1.0, "the engine tone has one level: full whenever it runs")
        self.assertEqual(m.levels["gear_shift"], 1.0, "the first frame's gear change is playing")
        self.assertEqual(m.levels["suspension"], 0.0, "nothing has moved yet")
        m.update(b, a, 0.5)
        m.render(480)
        self.assertAlmostEqual(m.levels["suspension"], exact.ease_in_out_cubic(0.5), msg="the rule's intensity")
        for _ in range(30):                                # 300 ms on, the 80 ms burst is long over
            m.render(480)
        self.assertLess(m.levels["gear_shift"], 0.05, "a burst falls away, half every 50 ms, so it is not missed")
        self.assertEqual(m.levels["engine"], 1.0)
        m.update(forza(active=False), None, 0.0)
        for _ in range(50):
            m.render(480)
        self.assertTrue(all(level < 0.01 for level in m.levels.values()), "not driving: every bar empties")

    def test_the_live_level_ignores_the_strength_but_not_the_switch(self):
        quiet = self.model(engine={"trim": 0.0})
        quiet.update(forza(), None, 0.0)
        quiet.render(480)
        self.assertEqual(quiet.levels["engine"], 1.0, "at 0 % the bar still moves, as the profiles' engine bar does")
        off = self.model(engine={"enabled": False})
        off.update(forza(), None, 0.0)
        off.render(480)
        self.assertEqual(off.levels["engine"], 0.0, "switched off: the voice never plays")


class AssettoTests(unittest.TestCase):
    def frame(self, wheels=(50.0,) * 4, abs_value=0.0, **kw) -> Telemetry:
        raw = bytearray(800)
        struct.pack_into("<4f", raw, 104, *wheels)
        struct.pack_into("<f", raw, 252, abs_value)
        struct.pack_into("<4f", raw, 88, 27.0, 27.0, 26.0, 26.0)       # tyre pressures: a valid frame
        struct.pack_into("<f", raw, 136, kw.pop("dirt", 0.0))          # front-left tyre dirt
        t = Telemetry(source="ace", active=True, rpm=6000.0, max_rpm=9000.0, gear=2, raw=bytes(raw))
        for k, v in kw.items():
            setattr(t, k, v)
        return t

    def test_neutral_never_fires_a_shift_and_slip_is_pre_shaped(self):
        m = ExactModel(SR, "ace", {}, rand01=lambda: 0.0)
        m.update(self.frame(gear=2, combined_slip=[7.5, 0.0, 40.0, 0.0]), None, 0.0)
        self.assertTrue(m.shift.running)
        m.shift.stop()
        m.update(self.frame(gear=0), None, 0.0)
        self.assertFalse(m.shift.running)
        m.update(self.frame(gear=2, combined_slip=[7.5, 0.0, 40.0, 0.0]), None, 0.0)
        self.assertAlmostEqual(m.slip[0].gain, gain_of(level_db(exact.ease_out_circ(0.5), -18.0)))
        self.assertFalse(m.slip[2].running, "undefined above 30: silent here")

    def test_abs_plays_about_12_percent_of_frames_and_off_stops_abs_without_breaking_wheel_lock(self):
        draws = iter([0.05, 0.5, 0.5, 0.5])                             # per wheel: 5 < 12 plays, 50 does not
        m = ExactModel(SR, "ace", {}, rand01=lambda: next(draws))
        m.update(self.frame(brake=0.9, abs_value=1.0), None, 0.0)
        self.assertTrue(m.abs[0].running)
        self.assertAlmostEqual(m.abs[0].gain, gain_of(-28.0))
        self.assertFalse(m.abs[1].running)
        m.cfg = {"abs": {"enabled": False}}
        m.update(self.frame(brake=0.9, abs_value=1.0, wheels=(5.0, 60.0, 60.0, 60.0)), None, 0.0)
        self.assertFalse(m.abs[0].running, "unticking ABS stops running ABS voices")
        self.assertTrue(m.lock[0].running, "unticking ABS leaves Wheel lock working")

    def test_an_invalid_frame_stops_everything(self):
        m = ExactModel(SR, "ace", {}, rand01=lambda: 0.0)
        m.update(self.frame(), None, 0.0)
        self.assertTrue(m.rpm_a.running)
        empty = Telemetry(source="ace", active=True, rpm=6000.0, max_rpm=9000.0, gear=0, raw=bytes(800))
        m.update(empty, None, 0.0)                         # gear 0, no rev limit, no tyre pressures
        self.assertFalse(any(v.running for v in m.voices()))

    def test_the_original_assetto_corsa_has_its_own_thresholds_and_an_off_track_texture(self):
        m = ExactModel(SR, "assetto_corsa", {}, rand01=lambda: 0.5)
        self.assertEqual(exact.model_for(self.frame(game="assetto_corsa"), SR, {}, None).game, "assetto_corsa")
        self.assertEqual(exact.model_for(self.frame(game="ace"), SR, {}, None).game, "ace")
        t = self.frame(max_rpm=8000.0, rpm=7900.0, brake=0.4, wheels=(1.0, 8.0, 8.0, 8.0), speed=20.0, dirt=2.5,
                       combined_slip=[3.0, 0.0, 9.0, 0.0])
        m.update(t, None, 0.0)
        self.assertTrue(m.rpm_c.running, "the rev limiter from 0.9801 of the static limit")
        self.assertAlmostEqual(m.rpm_c.param, (0.99 * 8000.0 / 60) / 2)
        self.assertTrue(m.lock[0].running, "brake over 0.3 and a mean wheel speed over 5")
        self.assertAlmostEqual(m.slip[0].gain, gain_of(level_db(exact.ease_out_circ(0.5), -18.0)))
        self.assertAlmostEqual(m.slip[2].gain, gain_of(level_db(exact.ease_out_circ(1.5), -18.0)), msg="no clamp before")
        speed = (2.5 / 5.0) * 20.0 * 3.6                                  # dirt x km/h = 36
        self.assertTrue(all(v.running for v in m.road))
        self.assertAlmostEqual(m.road[0].param, 18.0)                     # 18 x (0.8 + 0.4 x 0.5)
        self.assertAlmostEqual(m.road[0].gain, gain_of(level_db(exact.ease_out_circ(speed / 120.0), -14.0)))
        m.update(self.frame(dirt=0.0, speed=20.0), t, 0.01)
        self.assertFalse(any(v.running for v in m.road), "clean tyres: no texture")
        self.assertFalse(any(v.running for v in m.abs), "no ABS effect in this game")

    def test_acceleration_uses_the_assetto_clamps_without_pre_shaping(self):
        m = ExactModel(SR, "ace", {}, rand01=lambda: 0.0)
        m.update(self.frame(accel_long=2.5, accel_lat=0.0), None, 0.0)          # clamp 5 on the throttle side
        self.assertAlmostEqual(m.accel.gain, gain_of(level_db(exact.ease_in_out_cubic(0.5) / math.sqrt(2), -28.0)))
        self.assertEqual(m.accel.param, 48.0)


class EngineTests(unittest.TestCase):
    class Src:
        name = "forza"

        def __init__(self, tele):
            self.tele = tele

        def latest(self):
            return self.tele

    def engine(self, on: bool):
        import time
        cfg = config.load(Path(tempfile.mkdtemp()) / "config.json")
        cfg["exact"]["enabled"] = on
        tele = forza(rpm=4200.0)
        tele.t, tele.seq = time.perf_counter(), 1
        return HapticEngine(cfg, SR, [self.Src(tele)], seed=1)

    def test_it_is_the_default_and_one_switch_goes_back_to_the_profiles(self):
        from openshaker import gui
        cfg = config.load(Path(tempfile.mkdtemp()) / "config.json")
        self.assertEqual(cfg["exact"], {"enabled": True, "slider": "strength"})
        self.assertIn(("Direct oscillator effects (untick for the fitted presets)", ("exact", "enabled"), bool),
                      gui.App.ADVANCED_FIELDS)
        engine = self.engine(False)
        engine.render(480)
        self.assertIsNone(engine.exact, "switched off: the engine never builds it")
        path = Path(tempfile.mkdtemp()) / "config.json"
        cfg = config.load(path)
        cfg["exact"]["enabled"] = False
        config.save_user(cfg, path)
        self.assertIs(config.load(path)["exact"]["enabled"], False, "the switch is saved")

    def test_voice_changes_land_on_the_1024_grid_and_a_burst_is_sample_exact(self):
        m = ExactModel(SR, "forza", {"engine": {"enabled": False}}, grid=exact.GRID)
        first = m.render(500)                              # mid-grid ...
        m.update(forza(gear=3), None, 0.0)                 # ... a gear change arrives
        y = np.concatenate((first, m.render(SR)))
        sounding = np.flatnonzero(y)
        self.assertEqual(int(sounding[0]), 1024, "it starts on the next grid point")
        self.assertEqual(len(sounding), int(0.080 * SR), "and lasts 3840 samples exactly")

    def test_beamng_on_the_games_own_packets(self):
        m = ExactModel(SR, "beamng", {})
        self.assertEqual(m.covered, {"engine", "gear_shift", "wheel_lock", "acceleration", "impact", "suspension"})
        t = Telemetry(source="beamng", active=True, rpm=3000.0, max_rpm=7000.0, gear=2, speed=30.0,
                      extra={"wheel_speed": 10.0})
        m.update(t, None, 0.0)
        self.assertAlmostEqual(m.rpm_a.param, 50.0)
        self.assertAlmostEqual(m.rpm_a.gain, gain_of(-27.0))
        self.assertTrue(m.rpm_b.running, "the second voice")
        self.assertAlmostEqual(m.rpm_b.param, 4 * 50.0 / 2)
        self.assertAlmostEqual(m.rpm_b.gain, gain_of(-47.0))
        self.assertEqual(m.shift.remaining, int(0.160 * SR))
        self.assertTrue(m.lock_all.running, "wheels at a third of the road speed")
        self.assertAlmostEqual(m.lock_all.gain, gain_of(-25.2))
        t2 = Telemetry(source="beamng", active=True, rpm=3000.0, max_rpm=7000.0, gear=2, speed=30.0,
                       extra={"wheel_speed": 29.0})
        m.update(t2, t, 0.01)
        self.assertFalse(m.lock_all.running)
        self.assertFalse(m.accel.running, "no Motion Sim: nothing to feed the acceleration effects")
        m = ExactModel(SR, "beamng", {}, rand01=lambda: 0.0)
        a = Telemetry(source="beamng", active=True, rpm=3000.0, max_rpm=7000.0, gear=2, speed=30.0,
                      accel_long=9.0, accel_lat=0.0, accel_vert=10.0, extra={"motion": True, "wheel_speed": 30.0})
        m.update(a, None, 0.0)
        self.assertAlmostEqual(m.accel.gain, gain_of(level_db(1 / math.sqrt(2), -14.4)),
                               msg="speeding up at 9 m/s^2 = 0.9 units, over the 0.8 clamp")
        x = exact.ease_in_out_cubic(min(0.1 * 10.0, 2.0) / 2.0)
        self.assertEqual([v.gain for v in m.susp], [gain_of(level_db(x, -19.2))] * 4, "one value for all four")
        b = Telemetry(source="beamng", active=True, rpm=3000.0, max_rpm=7000.0, gear=2, speed=30.0,
                      accel_long=19.0, accel_lat=0.0, accel_vert=0.0, extra={"motion": True, "wheel_speed": 30.0})
        m.update(b, a, 0.01)
        self.assertTrue(m.coll[8].running and not m.coll[7].running, "speeding up: the rear pair")
        jerk = abs(1.9 - 0.9) / exact.BEAMNG_DT                           # the fake 0.0005 s step
        self.assertAlmostEqual(m.coll[8].gain, gain_of(level_db(exact.ease_in_out_cubic(min(jerk, 5000) / 5000), -14.4)))
        c = Telemetry(source="beamng", active=True, rpm=3000.0, max_rpm=7000.0, gear=2, speed=30.0,
                      accel_long=-9.0, accel_lat=0.0, accel_vert=0.0, extra={"motion": True, "wheel_speed": 30.0})
        m.update(c, b, 0.01)
        self.assertTrue(m.coll[7].running and not m.coll[8].running, "braking: the front pair")
        self.assertAlmostEqual(m.accel.gain, gain_of(level_db(exact.ease_in_out_cubic(0.5) / math.sqrt(2), -14.4)),
                               msg="braking uses the 1.8 clamp: 0.9 / 1.8")
        no_motion = Telemetry(source="beamng", active=True, rpm=3000.0, max_rpm=7000.0, gear=2, speed=30.0,
                              extra={"motion": False, "wheel_speed": 30.0})
        m.update(no_motion, c, 0.01)
        self.assertFalse(m.accel.running or any(v.running for v in m.susp) or any(v.running for v in m.coll.values()),
                         "Motion Sim dropping out stops its voices cleanly")

    def test_the_rev_limiter_tremolo_and_the_level_ramp(self):
        v = Voice(SR, SQUARE, 1, 0.001, tremolo=(10.0, 0.9))
        v.set(db=0.0)
        v.start()
        y = v.render(SR // 10)                                            # one 10 Hz cycle
        self.assertAlmostEqual(float(y[0]), 0.1, places=3, msg="starts at the low point, 1 - depth")
        self.assertAlmostEqual(float(y[SR // 20]), 1.0, places=3)
        self.assertAlmostEqual(float(y[SR // 40]), 0.55, places=3, msg="a linear triangle")
        m = ExactModel(SR, "forza", {}, grid=exact.GRID)
        m.update(forza(rpm=0.0, combined_slip=[1.0, 0, 0, 0]), None, 0.0)   # one triangle voice at full level
        m.render(1024)
        self.assertEqual(m.slip[0].applied_gain, m.slip[0].gain, "the ramp is over within the block")
        fresh = ExactModel(SR, "forza", {}, grid=exact.GRID)
        fresh.update(forza(rpm=0.0, combined_slip=[1.0, 0, 0, 0]), None, 0.0)
        fresh.slip[0].latch()
        ramp = fresh.slip[0].render(10)
        ref = Voice(SR, TRIANGLE, 1, 109.0)
        ref.set(db=-18.0)
        ref.start()
        np.testing.assert_allclose(ramp, ref.render(10) * (np.arange(1, 11) / exact.RAMP), atol=1e-9)

    def test_an_offline_render_of_a_logged_forza_drive_uses_the_model(self):
        from openshaker import compare
        frames = []
        for i in range(120):                               # two seconds of a logged drive, in drive time
            f = forza(rpm=4200.0)
            f.t = i / 60.0
            frames.append(f)
        cfg = config.load(Path(tempfile.mkdtemp()) / "config.json")
        y = compare.render_offline(frames, 2.0, cfg, ["engine"], seed=1)
        self.assertEqual(freq_of(y[SR // 2:SR // 2 + SR]), 70.0, "rpm / 60: the model, not the fitted curve")
        self.assertAlmostEqual(float(np.max(np.abs(y[SR:]))), 4 * gain_of(-28.0), places=3,
                               msg="at the model's level, and not stopped as stale")
        src = compare.OfflineSource()
        src.feed(frames[0], 1)
        self.assertEqual((frames[0].source, frames[0].game), ("offline", "forza"))
        replayed = Telemetry(source="replay_ace", active=True)
        self.assertEqual(exact.model_for(replayed, SR, {}, None).game, "ace")

    # -- every frame, in order, at a constant delay (the live engine) --------------------------------
    def live(self, grid=None, **effects):
        """A live engine on a real Source (it has the frame tap); publish() stamps frames on arrival."""
        from openshaker.sources.base import Source

        class Game(Source):
            name = "forza"
        cfg = config.load(Path(tempfile.mkdtemp()) / "config.json")
        if grid is not None:
            cfg["exact"]["grid"] = grid
        for name in cfg["effects"]:
            cfg["effects"][name]["enabled"] = name in effects
        source = Game()
        return HapticEngine(cfg, SR, [source], seed=1), source

    def test_every_frame_between_two_blocks_is_processed_in_order(self):
        engine, source = self.live(impact=True, gear_shift=True)
        for accel, gear in ((1.0, 3), (-30.0, 0), (1.0, 4)):          # a one-frame hit, a shift through neutral
            source.publish(forza(accel_long=accel, gear=gear, packet_ms=1000 + len(engine._frames) * 16))
        engine.render(480)
        engine.render(480)
        model = engine.exact
        self.assertGreater(model.hold_long.state, 0.0, "the middle frame's jerk was seen, not skipped")
        self.assertEqual(model.last_gear, 4)
        self.assertEqual(engine.exact_dropped, 0)

    def test_an_overfull_queue_drops_the_oldest_frames_and_counts_them(self):
        engine, source = self.live(engine=True)
        for i in range(exact.QUEUE_FRAMES + 10):
            source.publish(forza(rpm=3000.0 + i))
        self.assertEqual(engine.exact_dropped, 10)
        self.assertEqual(len(engine._frames), exact.QUEUE_FRAMES)
        engine.render(480)
        self.assertAlmostEqual(engine.prev.rpm, 3000.0 + exact.QUEUE_FRAMES + 9, msg="the newest frames survive")

    def test_a_frame_older_than_the_delay_plays_at_once_and_is_counted_as_late(self):
        import time
        engine, source = self.live(gear_shift=True)
        frame = forza(gear=3)
        source.publish(frame)
        frame.t = time.perf_counter() - 0.030              # 20 ms past the one-block delay
        y = engine.render(480)
        self.assertLessEqual(int(np.flatnonzero(y)[0]), PeakLimiter.DELAY + 1, "at the block start")
        self.assertEqual(engine.exact_late, 1)
        self.assertAlmostEqual(engine.exact_late_ms, 20.0, delta=2.0)

    def test_the_dropped_frame_count_is_in_the_status(self):
        from openshaker.runtime import Runtime
        rt = Runtime(config.load(None), demo=True, no_audio=True)
        self.addCleanup(rt.stop)
        rt.start()
        self.assertEqual(rt.status()["exact_dropped"], 0)
        rt.engine.exact_dropped = 7
        self.assertEqual(rt.status()["exact_dropped"], 7)
        self.assertEqual((rt.status()["exact_late"], rt.status()["exact_late_ms"]), (0, 0.0))

    def test_live_a_frame_takes_effect_one_block_after_it_arrived_at_its_own_sample(self):
        import time
        for age_ms in (2.0, 7.0):
            with self.subTest(age_ms=age_ms):
                engine, source = self.live(gear_shift=True)
                frame = forza(gear=3)
                source.publish(frame)
                frame.t = time.perf_counter() - age_ms / 1000.0        # it arrived this long before the block
                y = np.concatenate([engine.render(480) for _ in range(12)])
                first = int(np.flatnonzero(y)[0]) - PeakLimiter.DELAY   # less the limiter's fixed lookahead
                want = (10.0 - age_ms) / 1000.0 * SR                    # one 10 ms block after arrival
                self.assertAlmostEqual(first, want, delta=40, msg="not the block start, and no 1024 grid")
                self.assertEqual(engine.exact.grid, 0)
                self.assertEqual(engine.exact_late, 0)
                # a 1 ms ramp opens the burst, then it lasts its 80 ms to the sample
                self.assertEqual(int(np.flatnonzero(y)[-1]) - PeakLimiter.DELAY - first + 1, int(0.080 * SR))
                at = first + PeakLimiter.DELAY
                self.assertLess(abs(float(y[at])), abs(float(y[at + exact.RAMP])))

    def test_the_block_grid_is_still_there_for_offline_scoring(self):
        from openshaker import compare
        frames = []
        for i in range(60):
            f = forza(gear=3 if i >= 30 else 0, rpm=3000.0)
            f.t = i / 60.0
            frames.append(f)
        cfg = config.load(Path(tempfile.mkdtemp()) / "config.json")
        on_grid = compare.render_offline(frames, 1.0, cfg, ["gear_shift"], seed=1, exact_grid=exact.GRID)
        self.assertEqual((int(np.flatnonzero(on_grid)[0]) - PeakLimiter.DELAY) % exact.GRID, 0)
        cfg = config.load(Path(tempfile.mkdtemp()) / "config.json")
        at_block = compare.render_offline(frames, 1.0, cfg, ["gear_shift"], seed=1)
        self.assertEqual((int(np.flatnonzero(at_block)[0]) - PeakLimiter.DELAY) % 480, 0,
                         "offline without the grid: the block start")
        self.assertFalse(np.array_equal(on_grid, at_block))
        cfg = config.load(Path(tempfile.mkdtemp()) / "config.json")
        again = compare.render_offline(frames, 1.0, cfg, ["gear_shift"], seed=1)
        np.testing.assert_array_equal(at_block, again, "an offline render is repeatable")

    def test_the_two_slider_mappings(self):
        strength = ExactModel(SR, "forza", {"engine": {"trim": 0.5}})
        self.assertAlmostEqual(strength.db("rpm", 1.0), 2 * (-28.0 + 72.0) * 0.25 - 72.0)     # S = 0.25
        gain = ExactModel(SR, "forza", {"engine": {"trim": 0.5}}, slider="gain")
        self.assertAlmostEqual(gain.db("rpm", 1.0), -28.0 + 20 * math.log10(0.5))             # -6 dB
        self.assertEqual(gain_of(ExactModel(SR, "forza", {"engine": {"trim": 0.0}}, slider="gain").db("rpm", 1.0)), 0.0)
        for model in (strength, gain):
            model.cfg = {}
            self.assertAlmostEqual(model.db("rpm", 1.0), -28.0, msg="100 % is the reference in both")

    def test_switched_on_it_replaces_the_effects_for_a_game_it_knows(self):
        engine = self.engine(True)
        y = np.concatenate([engine.render(480) for _ in range(100)])
        self.assertIsNotNone(engine.exact)
        self.assertEqual(freq_of(y[:SR]), 70.0, "the engine tone at rpm / 60")
        engine.sources[0].tele.source = "trackmania"                   # a game the model has no wiring for
        engine.sources[0].tele.seq = 2
        engine.render(480)
        self.assertIsNone(engine.exact, "the profiles play it as before")

    def test_the_window_bars_show_the_effects_the_model_plays(self):
        engine = self.engine(True)
        for _ in range(3):
            engine.render(480)
        levels = {e.name: e.level for e in engine.effects}
        self.assertEqual(levels["engine"], 1.0, "the model's level reaches the effect the window reads")
        self.assertIn("engine:1.00", engine.levels())
        for name in engine.exact.covered:
            self.assertEqual(levels[name], engine.exact.levels[name])
        fitted = self.engine(False)
        for _ in range(3):
            fitted.render(480)
        self.assertGreater({e.name: e.level for e in fitted.effects}["engine"], 0.0, "the profiles report their own")


if __name__ == "__main__":
    unittest.main()
