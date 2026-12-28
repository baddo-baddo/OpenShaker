"""Direct oscillator voice model: turns telemetry directly into synthesized tones (config `exact.enabled`).

Where the fitted profiles use empirical curves and templates learned from audio recordings, this model
synthesizes plain oscillator voices (sine, square, triangle) whose frequency and level update on every
telemetry frame, with a dB-linear strength law and a mono sum of four corner channels. It is on by
default for the games in `GAMES`; with it off (Advanced, or `exact.enabled` false) nothing in this
module runs and the fitted profiles play everything.

Two choices are deliberately easy to change:
- `strength_from_trim` maps this app's 0-200 % strength onto the model's strength S (0..1);
- `GAMES` holds every per-game constant and input rule.
"""
from __future__ import annotations

import math
import random
import struct
from typing import Callable, Optional

import numpy as np

from .telemetry import Telemetry

SINE, SQUARE, TRIANGLE = 0, 1, 4
SILENT_DB = -96.0
FLOOR_DB = -72.0
STALE_S = 0.2                 # no new frame for this long: every voice stops
GRID = 1024                   # optional 1024-sample block grid for offline comparison renders;
                              # live play applies changes at the frame's own sample instead
LIVE_DELAY_BLOCKS = 1.0       # live: a frame takes effect this many audio blocks after it arrived, at the
                              # matching sample. One block is the least that is never late: every frame that
                              # arrived since the last block then falls inside the block being rendered
QUEUE_FRAMES = 512            # frames kept between two audio blocks; beyond it the oldest are dropped and counted
RAMP = 49                     # on the grid, a level change is a ramp of about this many samples, not a step
BEAMNG_DT = 0.0005            # BeamNG's collision clock: this much per frame, whatever the real time
BEAMNG_LONG_SIGN = 1.0        # +1: this reader's accel_long > 0 is "speeding up" for the model; -1 flips it
SLIDERS = ("strength", "gain")    # how this app's 0-200 % strength acts (see ExactModel.db)
HOLD_A = 0.239                # the collision hold filter's per-frame release
BAR_HALF_S = 0.05             # the live bars (ExactModel.levels) fall to half in this long, so the window,
                              # which looks about 7 times a second, still sees an 80 ms gear shift
CORNERS = {1: 1, 2: 1, 3: 1, 4: 1, 5: 2, 6: 2, 7: 2, 8: 2, 9: 4}     # position id -> corners fed (mono sum)
EPS = 1e-6


# -- shaping helpers ---------------------------------------------------------------------------------
def ease_in_out_cubic(t: float) -> float:
    return 4.0 * t ** 3 if t < 0.5 else 1.0 - (2.0 - 2.0 * t) ** 3 / 2.0


def ease_out_circ(t: float) -> float:
    inside = 1.0 - (1.0 - t) ** 2
    return math.sqrt(inside) if inside >= 0.0 else float("nan")       # undefined past t = 2


def level_db(x: float, base_db: float, strength: float = 0.5) -> float:
    """The level law: linear in dB against the intensity x; x = 1 plays at the base level when S = 0.5."""
    return 2.0 * (base_db + 72.0) * strength * x + FLOOR_DB


def gain_of(db: float) -> float:
    return 0.0 if not math.isfinite(db) or db <= SILENT_DB else 10.0 ** (db / 20.0)


def strength_from_trim(trim: float) -> float:
    """This app's strength (1.0 = 100 %) as the model's S: 100 % is the model's default 0.5, 200 % is 1."""
    return min(max(0.5 * float(trim), 0.0), 1.0)


class Hold:
    """Instant attack, exponential release, per frame (not per second)."""

    def __init__(self) -> None:
        self.state = 0.0

    def __call__(self, v: float) -> float:
        self.state = v if v > self.state else (1.0 - HOLD_A) * self.state + HOLD_A * v
        return self.state


# -- a voice -------------------------------------------------------------------------------------------
class Voice:
    """A free-running oscillator: waveform, frequency parameter, level, start/stop (phase is kept)."""

    def __init__(self, sr: int, wave: int = SINE, position: int = 9, param: float = 0.0,
                 tremolo: Optional[tuple] = None) -> None:
        self.sr, self.wave, self.position = sr, wave, position
        self.param = float(param)        # sine sounds at param Hz; square and triangle at param / 2
        self.gain = 0.0
        self.running = False
        self.remaining: Optional[int] = None      # samples left of a "play for N ms"
        self.phase = 0.0                 # sine and square: 0..1
        self.sign = 1.0                  # square
        self.q = 1.0                     # triangle: position on its 4-unit lap (1 = value 0, rising)
        self.tremolo = tremolo           # (Hz, depth) or None
        self.trem_phase = 0.0
        self.defer = False               # True: changes wait for latch() (the model's sample grid)
        self.ramp = False                # True: a level change is a ~1 ms ramp, not a step
        self.pending: list = []
        self.applied_gain = 0.0          # grid mode: the level actually sounding (ramps towards gain)
        self.x = 1.0                     # the intensity its rule last asked for, 0..1: the live bar, not the sound
        self.sounded = False             # it played in a render() since the model last looked (the live bar)

    def _do(self, change) -> None:
        if self.defer:
            self.pending.append(change)
        else:
            change()

    def latch(self) -> None:
        """Apply the changes made since the last grid point, in order."""
        if self.pending:
            pending, self.pending = self.pending, []
            for change in pending:
                change()

    def set(self, param: Optional[float] = None, db: Optional[float] = None, x: Optional[float] = None) -> None:
        """`x`: the intensity behind `db` (for the live bar only); left out, the voice keeps its last, 1.0 at first."""
        def change() -> None:
            if param is not None and math.isfinite(param):
                self.param = float(param)
            if db is not None:
                self.gain = gain_of(db)
            if x is not None:
                self.x = min(abs(x), 1.0) if math.isfinite(x) else 0.0
        self._do(change)

    def start(self) -> None:
        def change() -> None:
            self.running, self.remaining = True, None
        self._do(change)

    def stop(self) -> None:
        def change() -> None:
            self.running, self.remaining = False, None
        self._do(change)

    def play_for(self, ms: float) -> None:
        def change() -> None:
            self.running, self.remaining = True, int(round(ms * self.sr / 1000.0))
        self._do(change)

    def render(self, n: int) -> Optional[np.ndarray]:
        if not self.running:
            return None
        m = n if self.remaining is None else min(n, self.remaining)
        if self.remaining is not None:
            self.remaining -= m
            if self.remaining <= 0:
                self.running, self.remaining = False, None
        if m <= 0:
            return None
        self.sounded = True
        inc = self.param / self.sr
        k = np.arange(1, m + 1, dtype=np.float64)
        if self.wave == SINE:
            ph = self.phase + inc * np.arange(m, dtype=np.float64)
            y = np.sin(2.0 * np.pi * ph)
            self.phase = float((self.phase + inc * m) % 1.0)
        elif self.wave == SQUARE:
            total = self.phase + inc * k
            flips = np.floor(total)
            y = self.sign * np.where(np.concatenate(([0.0], flips[:-1])) % 2 == 0, 1.0, -1.0)
            self.sign *= 1.0 if int(flips[-1]) % 2 == 0 else -1.0
            self.phase = float(total[-1] - flips[-1])
        else:
            q = (self.q + 2.0 * inc * np.arange(m, dtype=np.float64)) % 4.0
            y = np.where(q < 2.0, q - 1.0, 3.0 - q)
            self.q = float((self.q + 2.0 * inc * m) % 4.0)
        if self.ramp and self.applied_gain != self.gain:       # a level change is a short ramp, not a step
            r = min(RAMP, m)
            env = np.full(m, self.gain)
            env[:r] = self.applied_gain + (self.gain - self.applied_gain) * (np.arange(1, r + 1) / RAMP)
            self.applied_gain = float(env[-1]) if r == RAMP else self.gain
            y = y * env * CORNERS.get(self.position, 1)
        else:
            y = y * (self.gain * CORNERS.get(self.position, 1))
        if self.tremolo is not None:
            hz, depth = self.tremolo            # between 1 - depth and 1 on a linear triangle, from the low point
            tp = (self.trem_phase + hz / self.sr * np.arange(m, dtype=np.float64)) % 1.0
            y = y * ((1.0 - depth) + depth * np.where(tp < 0.5, 2.0 * tp, 2.0 - 2.0 * tp))
            self.trem_phase = float((self.trem_phase + hz / self.sr * m) % 1.0)
        if m < n:
            y = np.concatenate((y, np.zeros(n - m)))
        return y


# -- what a game feeds the effects ------------------------------------------------------------------------
class Frame:
    """One telemetry frame in the model's own terms. Fields left None switch that effect off."""

    def __init__(self) -> None:
        self.driving = True
        self.dt = 0.0
        self.rpm = 0.0
        self.max_rpm = 0.0
        self.rpm_gate = 0.0              # the engine voice only plays at or above this rpm
        self.gear = 0
        self.speed = 0.0
        self.on_strip: Optional[list] = None
        self.susp_v: Optional[list] = None
        self.slip_x: Optional[list] = None            # per-wheel slip intensity, already 0..1 (or NaN)
        self.lock: Optional[tuple] = None             # (brake, reference speed, [wheel speeds])
        self.lock_single: Optional[tuple] = None      # (lock ratio, reference speed): the one-voice form
        self.acc: Optional[tuple] = None              # (longitudinal, lateral) for Acceleration
        self.jerk_acc: Optional[tuple] = None         # (longitudinal, lateral) for Collision
        self.abs: Optional[tuple] = None              # (brake, reference speed, active)
        self.road_speed: Optional[float] = None       # Road Texture's speed input (one value for all wheels)


def _finite(x: float) -> float:
    return float(x) if math.isfinite(x) else 0.0


def _travel_velocity(tele: Telemetry, prev: Optional[Telemetry], dt: float) -> list:
    if prev is None or dt <= 0.0:
        return [0.0] * 4
    return [_finite((a - b) / dt) for a, b in zip(tele.susp_travel_m, prev.susp_travel_m)]


def forza_frame(tele: Telemetry, prev: Optional[Telemetry], dt: float) -> Frame:
    f = Frame()
    if tele.packet_ms is not None and prev is not None and prev.packet_ms is not None:
        dt = (tele.packet_ms - prev.packet_ms) / 1000.0           # the game's own packet clock
    f.dt, f.driving = dt, bool(tele.active)
    f.rpm, f.max_rpm, f.rpm_gate, f.gear = tele.rpm, tele.max_rpm * 0.85, 300.0, tele.gear
    f.speed = tele.speed
    f.on_strip = list(tele.rumble_strip)
    f.susp_v = _travel_velocity(tele, prev, dt)
    f.slip_x = [min(max(s, 0.0), 1.0) for s in tele.combined_slip]
    raw = tele.raw or b""
    if len(raw) >= 116:
        wheels = list(struct.unpack_from("<4f", raw, 100))           # wheel rotation speeds, rad/s
        f.lock = (tele.brake * 255.0, sum(wheels) / 4.0, wheels)
    f.acc = (tele.accel_long / 9.81, tele.accel_lat / 9.81)
    f.jerk_acc = (tele.accel_long * 9.81, tele.accel_lat * 9.81)
    return f


def assetto_classic_frame(tele: Telemetry, prev: Optional[Telemetry], dt: float) -> Frame:
    """The original Assetto Corsa. dt is wall-clock between physics updates."""
    f = Frame()
    f.dt, f.driving = dt, bool(tele.active)                    # active = the game's status is "live"
    f.rpm, f.max_rpm, f.gear = tele.rpm, tele.max_rpm * 0.99, tele.gear
    f.speed = tele.speed
    f.susp_v = _travel_velocity(tele, prev, dt)
    f.slip_x = [min(ease_out_circ(s / 6.0), 1.0) for s in tele.combined_slip]
    f.acc = f.jerk_acc = (tele.accel_long, tele.accel_lat)
    raw = tele.raw or b""
    if len(raw) >= 256:
        wheels = list(struct.unpack_from("<4f", raw, 104))
        dirt, = struct.unpack_from("<f", raw, 136)                # front-left tyre dirt level
        f.lock = (tele.brake, sum(wheels) / 4.0, wheels)
        f.road_speed = (min(dirt, 5.0) / 5.0) * tele.speed * 3.6
    return f


def assetto_frame(tele: Telemetry, prev: Optional[Telemetry], dt: float) -> Frame:
    """Assetto Corsa EVO and Competizione, on this app's own reader. There is no speed or engine gate;
    this app's "session is live" check stays (menus and replays are silent)."""
    f = Frame()
    f.dt, f.driving = dt, bool(tele.active)
    f.rpm, f.max_rpm, f.gear = tele.rpm, tele.max_rpm, tele.gear
    f.speed = tele.speed
    f.susp_v = _travel_velocity(tele, prev, dt)
    f.slip_x = [ease_out_circ(s / 15.0) for s in tele.combined_slip]   # no clamp: undefined above 30
    f.acc = f.jerk_acc = (tele.accel_long, tele.accel_lat)
    raw = tele.raw or b""
    if len(raw) >= 600:                                    # the invalid-frame test
        gear_raw, = struct.unpack_from("<i", raw, 16)
        max_rpm, = struct.unpack_from("<i", raw, 588)
        pressures = struct.unpack_from("<4f", raw, 88)
        if gear_raw == 0 and max_rpm == 0 and all(abs(p) < EPS for p in pressures):
            f.driving = False
    if len(raw) >= 256:
        wheels = list(struct.unpack_from("<4f", raw, 104))           # wheel angular speeds
        abs_value, = struct.unpack_from("<f", raw, 252)
        f.lock = (tele.brake, sum(wheels) / 4.0, wheels)
        f.abs = (tele.brake, sum(abs(w) for w in wheels) / 4.0, abs_value > 0.0)
    return f


def beamng_frame(tele: Telemetry, prev: Optional[Telemetry], dt: float) -> Frame:
    """BeamNG.drive over its built-in OutGauge (engine, gears, wheel lock) and Motion Sim (acceleration,
    collision and suspension)."""
    f = Frame()
    f.dt, f.driving = dt, bool(tele.active)
    f.rpm, f.max_rpm, f.gear = tele.rpm, 0.99 * tele.max_rpm, tele.gear
    f.speed = tele.speed
    extra = tele.extra or {}
    wheel = extra.get("wheel_speed")
    if wheel is None and "wheel_speed" not in extra and tele.speed > EPS:
        # a logged drive has no wheel-speed column: undo the reader's slip figure, which was made from it
        from .sources.beamng import SLIP_FULL
        wheel = abs(tele.speed + tele.slip_ratio[0] * SLIP_FULL * max(tele.speed, 2.0))
    if wheel is not None and tele.speed > EPS:
        f.lock_single = ((tele.speed - wheel) / tele.speed, tele.speed)
    if extra.get("motion", True):              # Motion Sim: car-frame m/s^2 without gravity; one unit is 10 m/s^2
                                               # (a logged drive does not say: its acceleration columns are used)
        f.dt = BEAMNG_DT
        # positive = speeding up (the 0.8 clamp, the rear collision pair), negative = braking (1.8, front).
        # This reader's accel_long already follows the ground speed's rate of change. The lateral sign only
        # picks the left or right collision pair, which sound the same on one shaker. BEAMNG_LONG_SIGN is
        # the one switch should the live game turn out the other way round.
        f.acc = f.jerk_acc = (BEAMNG_LONG_SIGN * 0.1 * tele.accel_long, 0.1 * tele.accel_lat)
        f.susp_v = [0.1 * abs(tele.accel_vert)] * 4          # the same vertical value for all four voices
    return f


GAMES = {
    "beamng": {
        "frame": beamng_frame,
        "levels": {"rpm": -27.0, "gear_shift": -28.0, "wheel_lock": -25.2, "acceleration": -14.4,
                   "collision": -14.4, "suspension": -19.2},
        "shift_ms": 160.0, "allow_gear_0": False, "lock_min": (0.5, 16.0), "second_voice": True,
        "acc_clamps": (0.8, 1.8, 1.5), "acc_pre_shape": False, "susp_limit": 2.0,
    },
    "assetto_corsa": {
        "frame": assetto_classic_frame,
        "levels": {"rpm": -28.0, "road_texture": -14.0, "gear_shift": -22.0, "acceleration": -20.0,
                   "collision": -12.0, "suspension": -22.0, "wheel_lock": -22.0, "wheel_slip": -18.0},
        "shift_ms": 80.0, "allow_gear_0": False, "susp_limit": 0.3, "lock_min": (0.3, 5.0),
        "acc_clamps": (5.0, 10.0, 30.0), "acc_pre_shape": False, "second_voice": False,
        "road": (120.0, 18.0, 1.0),          # speed limit, base Hz and weight of the one surface it uses
    },
    "forza": {
        "frame": forza_frame,
        "levels": {"rpm": -28.0, "rumble": -12.0, "gear_shift": -22.0, "acceleration": -16.0, "collision": -16.0,
                   "suspension": -22.0, "wheel_lock": -22.0, "wheel_slip": -18.0, "shift_indicator": -20.0},
        "shift_ms": 80.0, "allow_gear_0": True, "susp_limit": 0.3, "lock_min": (0.5, 16.0),
        "acc_clamps": (1.5, 4.0, 4.0), "acc_pre_shape": True, "second_voice": False,
    },
    "ace": {
        "frame": assetto_frame,
        "levels": {"rpm": -28.0, "gear_shift": -22.0, "acceleration": -28.0, "collision": -16.0,
                   "suspension": -22.0, "wheel_lock": -22.0, "wheel_slip": -18.0, "abs": -28.0},
        "shift_ms": 80.0, "allow_gear_0": False, "susp_limit": 0.3, "lock_min": (0.5, 16.0),
        "acc_clamps": (5.0, 10.0, 30.0), "acc_pre_shape": False, "second_voice": False,
        "abs_min": (0.5, 1.0), "abs_percent": 12,
    },
}
GAME_ALIASES = {"replay_ace": "ace"}       # drive-log source names that are one of the games above
PLUGIN_GAMES = {"fm": "forza", "fh5": "forza", "fh6": "forza", "ace": "ace", "beamng": "beamng"}   # meta.json "plugin"
# this app's effect names -> the model's, for the on/off switches and strengths
EFFECT_KEYS = {"rpm": "engine", "gear_shift": "gear_shift", "shift_indicator": "shift_indicator", "rumble": "road",
               "road_texture": "road",
               "suspension": "suspension", "wheel_slip": "wheel_slip", "wheel_lock": "wheel_lock",
               "acceleration": "acceleration", "collision": "impact", "abs": "abs"}


class ExactModel:
    """Every voice of one game, updated per frame and rendered as the mono sum."""

    def __init__(self, sr: int, game: str, effects_cfg: Optional[dict] = None,
                 rand01: Callable[[], float] = random.random, grid: int = 0, slider: str = "strength",
                 ramp: Optional[bool] = None) -> None:
        self.sr, self.game, self.g = sr, game, GAMES[game]
        self.cfg = effects_cfg or {}
        self.rand01 = rand01
        self.grid = int(grid)            # 0: changes apply at the frame's own sample; GRID: on that block grid
        self.events: list = []           # frames waiting for their sample: (clock, tele, prev, dt), in order
        self.slider = slider if slider in SLIDERS else "strength"
        self.clock = 0                   # samples rendered
        # this app's effects the model plays for this game; the engine leaves every other one to the profile
        self.covered = {EFFECT_KEYS[name] for name in self.g["levels"]}
        v = lambda wave, pos, param=0.0, **kw: Voice(sr, wave, pos, param, **kw)       # noqa: E731
        self.rpm_a, self.rpm_b = v(SINE, 9), v(SINE, 9)
        self.rpm_c = v(SINE, 9, tremolo=(10.0, 0.9))
        self.shift = v(SQUARE, 9)
        self.indicator = v(SINE, 9, 70.0)
        self.strips = [v(SINE, i) for i in (1, 2, 3, 4)]
        self.road = [v(SINE, i) for i in (1, 2, 3, 4)]
        self.susp = [v(SQUARE, i, 82.6) for i in (1, 2, 3, 4)]
        self.slip = [v(TRIANGLE, i, 109.0) for i in (1, 2, 3, 4)]
        self.lock = [v(SINE, i, 56.3) for i in (1, 2, 3, 4)]
        self.lock_all = v(SINE, 9, 56.3)
        self.accel = v(SINE, 9)
        self.coll = {i: v(SQUARE, i, 60.0) for i in (5, 6, 7, 8)}
        self.abs = [v(SINE, i, 56.3) for i in (1, 2, 3, 4)]
        self.hold_long, self.hold_lat = Hold(), Hold()
        self.last_gear = 0
        self.prev_acc: Optional[tuple] = None
        # the live bars: how hard each covered effect is being driven, 0..1 before the user's strength (as the
        # profiles' effects report it), by this app's effect names. The engine copies it to Effect.level.
        self.levels = {name: 0.0 for name in self.covered}
        self._bar_voices = [(name, voice) for name, group in (
            ("engine", (self.rpm_a, self.rpm_b, self.rpm_c)), ("gear_shift", (self.shift,)),
            ("shift_indicator", (self.indicator,)), ("road", (*self.strips, *self.road)),
            ("suspension", self.susp), ("wheel_slip", self.slip), ("wheel_lock", (*self.lock, self.lock_all)),
            ("acceleration", (self.accel,)), ("impact", self.coll.values()), ("abs", self.abs),
        ) if name in self.covered for voice in group]
        for voice in self.voices():
            voice.defer = self.grid > 0
            voice.ramp = self.grid > 0 if ramp is None else bool(ramp)

    def schedule(self, tele: Telemetry, prev: Optional[Telemetry], dt: float, offset: int = 0) -> None:
        """Run this frame's effect rules `offset` samples from now (never before an earlier frame)."""
        when = self.clock + max(int(offset), 0)
        if self.events and when < self.events[-1][0]:
            when = self.events[-1][0]
        self.events.append((when, tele, prev, dt))

    # -- helpers --
    def voices(self) -> list:
        return [self.rpm_a, self.rpm_b, self.rpm_c, self.shift, self.indicator, *self.strips, *self.road, *self.susp,
                *self.slip, *self.lock, self.lock_all, self.accel, *self.coll.values(), *self.abs]

    def stop_all(self) -> None:
        for voice in self.voices():
            voice.stop()

    def on(self, effect: str) -> bool:
        """The game has this effect, and the user has not switched it off."""
        return effect in self.g["levels"] and self.cfg.get(EFFECT_KEYS[effect], {}).get("enabled", True) is not False

    def db(self, effect: str, x: float) -> float:
        """The level for intensity x at the user's strength. slider "strength": the 0-200 % strength is the
        model's own S (100 % = 0.5), so it stretches the whole dB span.
        slider "gain": S stays 0.5 and the strength is a plain volume (200 % = +6 dB, 0 % = silent)."""
        trim = float(self.cfg.get(EFFECT_KEYS[effect], {}).get("trim", 1.0))
        if self.slider == "gain":
            db = level_db(x, self.g["levels"][effect], 0.5)
            return db + 20.0 * math.log10(trim) if trim > 0.0 else -math.inf
        return level_db(x, self.g["levels"][effect], strength_from_trim(trim))

    # -- per frame --
    def update(self, tele: Telemetry, prev: Optional[Telemetry], dt: float) -> None:
        f = self.g["frame"](tele, prev, dt)
        if not f.driving:
            self.stop_all()
            return
        self._rpm(f)
        self._gear_shift(f)
        self._shift_indicator(f)
        self._rumble(f)
        self._suspension(f)
        self._slip(f)
        self._lock(f)
        self._acceleration(f)
        self._collision(f)
        self._abs(f)
        self._road_texture(f)

    def _off(self, effect: str, voices) -> bool:
        if self.on(effect):
            return False
        for voice in voices:
            voice.stop()
        return True

    def _rpm(self, f: Frame) -> None:
        voices = (self.rpm_a, self.rpm_b, self.rpm_c)
        if self._off("rpm", voices):
            return
        if abs(f.rpm) < EPS or f.rpm < f.rpm_gate or f.max_rpm <= 0.0:
            for voice in voices:
                voice.stop()
            return
        n = math.ceil(f.max_rpm / 12000.0)
        freq = f.rpm / n / 60.0
        db = self.db("rpm", 1.0)          # w = 1, t = 0 and throttle = 1 in every game: constant level
        self.rpm_a.set(freq, db)
        self.rpm_a.start()
        if self.g["second_voice"]:
            self.rpm_b.set(4 * freq / 2.0, db - 20.0)
            self.rpm_b.start()
        if f.rpm >= 0.99 * f.max_rpm:
            self.rpm_c.set((f.max_rpm / 60.0) / 2.0, db)
            self.rpm_c.start()
        else:
            self.rpm_c.stop()

    def _gear_shift(self, f: Frame) -> None:
        if self.on("gear_shift") and f.gear != self.last_gear and (f.gear != 0 or self.g["allow_gear_0"]):
            self.shift.set(f.rpm / 60.0, self.db("gear_shift", 1.0))       # a square: sounds at rpm / 120 Hz
            self.shift.play_for(self.g["shift_ms"])
        elif not self.on("gear_shift"):
            self.shift.stop()
        self.last_gear = f.gear

    def _shift_indicator(self, f: Frame) -> None:
        if self._off("shift_indicator", (self.indicator,)):
            return
        if 1 <= f.gear < 99 and f.max_rpm > 0.0 and f.rpm >= f.max_rpm * 0.99:
            self.indicator.set(db=self.db("shift_indicator", 1.0))
            self.indicator.start()
        else:
            self.indicator.stop()

    def _rumble(self, f: Frame) -> None:
        if self._off("rumble", self.strips):
            return
        if f.on_strip is None:
            for voice in self.strips:
                voice.stop()
            return
        freq = f.speed / 0.8
        for voice, on_strip in zip(self.strips, f.on_strip):
            if on_strip and abs(freq) > EPS:
                voice.set(freq, self.db("rumble", 1.0))
                voice.start()
            else:
                voice.stop()

    def _road_texture(self, f: Frame) -> None:
        if "road_texture" not in self.g["levels"] or self._off("road_texture", self.road):
            return
        if f.road_speed is None:
            for voice in self.road:
                voice.stop()
            return
        limit, base, weight = self.g["road"]
        x = ease_out_circ(abs(min(f.road_speed, limit) / limit)) * weight
        for voice in self.road:
            if abs(f.road_speed) < EPS:
                voice.stop()
            else:
                voice.set(base * (0.8 + 0.4 * self.rand01()), self.db("road_texture", x), x)   # redrawn per voice
                voice.start()

    def _suspension(self, f: Frame) -> None:
        if self._off("suspension", self.susp):
            return
        if f.susp_v is None:
            for voice in self.susp:
                voice.stop()
            return
        limit = self.g["susp_limit"]
        for voice, velocity in zip(self.susp, f.susp_v):
            x = ease_in_out_cubic(min(abs(velocity), limit) / limit)
            if abs(x) <= EPS:
                voice.stop()
            else:
                voice.set(db=self.db("suspension", x), x=x)
                voice.start()

    def _slip(self, f: Frame) -> None:
        if self._off("wheel_slip", self.slip):
            return
        if f.slip_x is None:
            for voice in self.slip:
                voice.stop()
            return
        for voice, x in zip(self.slip, f.slip_x):
            if not math.isfinite(x) or abs(x) < EPS:
                voice.stop()
            else:
                voice.set(db=self.db("wheel_slip", x), x=x)
                voice.start()

    def _lock(self, f: Frame) -> None:
        if self._off("wheel_lock", (*self.lock, self.lock_all)):
            return
        a_min, b_min = self.g["lock_min"]
        if f.lock_single is not None:              # one voice: the lock ratio against the reference speed
            r, b = f.lock_single
            if r <= a_min or b <= b_min:
                self.lock_all.stop()
            else:
                self.lock_all.set(db=self.db("wheel_lock", 1.0))
                self.lock_all.start()
        else:
            self.lock_all.stop()
        if f.lock is None:
            for voice in self.lock:
                voice.stop()
            return
        a, b, wheels = f.lock
        for voice, c in zip(self.lock, wheels):
            if a <= a_min or b <= b_min or c >= 0.4 * b:
                voice.stop()
            else:
                voice.set(db=self.db("wheel_lock", 1.0 - c / b), x=1.0 - c / b)
                voice.start()

    def _acceleration(self, f: Frame) -> None:
        if self._off("acceleration", (self.accel,)):
            return
        if f.acc is None:
            self.accel.stop()
            return
        a_long, a_lat = f.acc
        c_pos, c_neg, c_lat = self.g["acc_clamps"]
        c = c_pos if a_long > 0 else c_neg
        n_long, n_lat = min(abs(a_long), c) / c, min(abs(a_lat), c_lat) / c_lat
        if self.g["acc_pre_shape"]:
            n_long, n_lat = ease_out_circ(n_long), ease_out_circ(n_lat)
        x = math.sqrt(ease_in_out_cubic(n_long) ** 2 + ease_in_out_cubic(n_lat) ** 2) / math.sqrt(2.0)
        if abs(x) < EPS:
            self.accel.stop()
        else:
            self.accel.set(48.0 + self.rand01() * (72.0 - 48.0), self.db("acceleration", x), x)   # redrawn every frame
            self.accel.start()

    def _collision(self, f: Frame) -> None:
        if self._off("collision", self.coll.values()):
            return
        if f.jerk_acc is None:
            self.prev_acc = None
            for voice in self.coll.values():
                voice.stop()
            return
        a_long, a_lat = f.jerk_acc
        prev, self.prev_acc = self.prev_acc, (a_long, a_lat)
        if not (math.isfinite(a_long) and math.isfinite(a_lat)):
            self.prev_acc = prev
            return
        p_long, p_lat = prev if prev is not None else (a_long, a_lat)
        if f.dt != 0.0:
            x_long = ease_in_out_cubic(self.hold_long(min(abs(a_long - p_long) / abs(f.dt), 5000.0) / 5000.0))
            x_lat = ease_in_out_cubic(self.hold_lat(min(abs(a_lat - p_lat) / abs(f.dt), 5000.0) / 5000.0))
        else:
            x_long = x_lat = 0.0
        for value, x, positive, negative in ((a_long, x_long, 8, 7), (a_lat, x_lat, 6, 5)):
            if abs(value) < EPS:
                self.coll[positive].stop()
                self.coll[negative].stop()
            else:
                play, rest = (positive, negative) if value > 0 else (negative, positive)
                self.coll[play].set(db=self.db("collision", x), x=x)
                self.coll[play].start()
                self.coll[rest].stop()

    def _abs(self, f: Frame) -> None:
        if "abs" not in self.g["levels"] or self._off("abs", self.abs):
            return
        if f.abs is None:
            for voice in self.abs:
                voice.stop()
            return
        a, b, active = f.abs
        a_min, b_min = self.g["abs_min"]
        for voice in self.abs:
            if a <= a_min or b <= b_min or not active:
                voice.stop()
            elif int(self.rand01() * 101) < self.g["abs_percent"]:
                voice.set(db=self.db("abs", 1.0))
                voice.start()
            else:
                voice.stop()

    def render(self, n: int) -> np.ndarray:
        out = np.zeros(n, dtype=np.float64)
        voices = self.voices()
        done = 0
        while done < n:
            while self.events and self.events[0][0] <= self.clock:      # frames whose sample has come
                _when, tele, prev, dt = self.events.pop(0)
                self.update(tele, prev, dt)
            m = n - done
            if self.events:
                m = min(m, self.events[0][0] - self.clock)             # render up to the next frame's sample
            if self.grid:
                if self.clock % self.grid == 0:
                    for voice in voices:
                        voice.latch()            # starts, frequencies and levels land on the grid
                m = min(m, self.grid - self.clock % self.grid)
            for voice in voices:
                y = voice.render(m)              # a timed stop ends to the sample inside the segment
                if y is not None:
                    out[done:done + m] += y
            done += m
            self.clock += m
        now: dict = {}
        for name, voice in self._bar_voices:      # what played in this block, at its rule's intensity
            if voice.sounded:
                voice.sounded = False
                now[name] = max(now.get(name, 0.0), voice.x)
        fall = 0.5 ** (n / (BAR_HALF_S * self.sr))
        for name, level in self.levels.items():
            self.levels[name] = max(level * fall, now.get(name, 0.0))
        return out.astype(np.float32)


def model_for(tele: Optional[Telemetry], sr: int, effects_cfg: dict, current: Optional[ExactModel],
              slider: str = "strength", grid: int = 0) -> Optional[ExactModel]:
    """The model for the game sending `tele` (kept while the game stays the same), or None when the exact
    model has no wiring for that game."""
    if tele is None:
        return None
    game = tele.game or tele.source            # `game` when the source name does not say (offline, ACE's reader)
    game = GAME_ALIASES.get(game, game)
    if game not in GAMES:
        return None
    if current is not None and current.game == game:
        current.cfg, current.slider = effects_cfg, slider if slider in SLIDERS else "strength"
        return current
    return ExactModel(sr, game, effects_cfg, grid=grid, slider=slider, ramp=True)
