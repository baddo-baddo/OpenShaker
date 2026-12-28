# How OpenShaker was tuned against HaptiConnect

> **This page documents the 1.0 fitted presets.** Until version 1.0.3, OpenShaker used only the recording-fitted
> presets shown in the spectrograms and tables below. Since version 1.1.0, most effects in the Forza games, the
> Assetto Corsa games and BeamNG.drive use [direct oscillator synthesis](../README.md#direct-oscillator-synthesis),
> which scored closer on these same held-out lap recordings (`FM 2.18 -> 2.07`, `FH 3.16 -> 1.79`,
> `ACE 2.27 -> 2.25`, `BeamNG 1.85 -> 1.45`).
>
> The app still includes the fitted presets. Untick **Advanced... > Direct oscillator effects** to play them.

![Spectral distance between OpenShaker's fitted presets and HaptiConnect across tuning rounds on held-out drives](images/improvement.png)

## The problem

HaptiConnect is ButtKicker's software for turning racing-game telemetry into bass-shaker audio. OpenShaker was built to replace it for five practical reasons:

- **No updates since June 2025.** Version 2.7.0 remains its latest release.
- **No Forza Horizon 6 support.** HaptiConnect has no Horizon 6 plugin, and its Forza plugins only listen while their own game executable is running, so Horizon 6 cannot use the Horizon 5 plugin directly. (We measured Horizon 6 by replaying its telemetry into the Horizon 5 plugin while Horizon 5 sat at its menu.)
- **Broken Assetto Corsa EVO support.** HaptiConnect reads the old shared-memory names (`acpmf_*`), while Early Access v0.6 moved to `acevo_pmf_*` with a new layout, so HaptiConnect receives no data.
- **Unreliable device persistence.** HaptiConnect stores the Windows device ID rather than the device name, so USB re-enumeration breaks game port binding until the output is re-selected.
- **Variable latency.** On recorded Forza replays (17 ms packet interval), median gear-shift latency in HaptiConnect was 75-92 ms, jumping between 73 and 249 ms within a single Horizon 5 replay and reaching 200-340 ms on single Forza Motorsport shifts. The maintainer also observed latency drift over long Motorsport sessions, though our short replays are too brief to test long-session drift.

OpenShaker renders fixed 10 ms audio blocks with a constant 1.3 ms limiter look-ahead (live gear-shift latency measured ~23 ms median on replayed Forza telemetry in 1.1.0; full transducer end-to-end latency has not been instrumented yet).

The tuning target for the 1.0 presets was **matching HaptiConnect's output on recorded laps, loudness included**, measured from digital loopback recordings one effect at a time.

> **Attribution and scope.** Measurement, curve fitting and code were built with **Gemini**, Google's AI assistant, under the maintainer's direction and testing on a ButtKicker PRO rig. Every result below was scored against recordings of HaptiConnect's output on one rig and a small set of drives. If your hardware or game feels off, [send a feel report](#tell-us-how-it-feels).

## Chapter 1: play the same drive through both

Every comparison feeds the exact same recorded drive into both apps:

1. **Log telemetry during a real lap** (engine speed, gear, g-forces, suspension, wheel slip, kerbs). Forza raw UDP packets are saved byte for byte. Early Assetto Corsa EVO drives were replayed from logged CSV columns.
2. **Replay that telemetry into HaptiConnect** while the game sits at its menu, and capture HaptiConnect's output via Windows WASAPI digital loopback (exact digital signal, no microphone).
3. **Render OpenShaker offline from the same telemetry** through the shipping audio engine and compare the two outputs.

Because HaptiConnect typically lags telemetry by 65-90 ms, the scorer aligns each recording in 5 ms steps before comparing spectrograms (15-150 Hz).

## Chapter 2: measuring each effect in the recordings

Initial synthetic probes (slow rev sweeps, isolated gear shifts, stepped bumps) missed several conditions: the shift-light probe never triggered HaptiConnect, and the rumble-strip probe triggered only once (all four wheels on a strip at 35 m/s). Direct line-by-line measurements on real lap recordings corrected those early assumptions:

- **Rumble-strip pitch has no 42 Hz ceiling.** Early lap inspection mistook the 41 Hz continuous road rumble (which also runs on kerbs) for a frequency cap. Measuring the kerb voice directly showed a linear pitch of 1.25 Hz per m/s with no ceiling within driving speeds (76 Hz at 61 m/s).
- **Shift indicator steps on at 84 % of max rpm.** Rather than fading in, HaptiConnect switches on a flat 70 Hz tone near 84 % of max rpm, ignores throttle lift-off, and mutes in reverse.
- **Gear-shift pitch is half the engine pitch.** Gear-shift bursts are 80 ms (165 ms in BeamNG) square waves at `rpm / 120` Hz (`0.5 x` the `rpm / 60` engine tone). Early calibration runs held 4,000 rpm (`4000 / 120 = 33.3 Hz`), which had looked like a fixed ~33 Hz thump.
- **Forza Motorsport plugin reads Horizon byte offsets.** HaptiConnect's Forza Motorsport plugin reads gear and pedals at byte 244 (the Forza Horizon offset) instead of byte 232 (Motorsport Car Dash). Fed native 331-byte Motorsport packets, its gear shift, wheel lock and shift light never fire. Our replay tool converts Motorsport drives to the 324-byte Horizon layout when recording HaptiConnect references.
- **Left-channel output only.** HaptiConnect writes exclusively to the left channel and zeroes the right channel. Auditing this exposed a bug where OpenShaker opened a mono stream that Windows WASAPI duplicated to both channels (+6 dB on summing shakers). OpenShaker 1.0.0 opens the device's full stereo width and zeroes unused channels.
- **Non-linear strength slider.** At 50 % on HaptiConnect's slider, output is at least 15.8 dB below 100 % rather than 6 dB.
- **Look-ahead peak limiter.** Clean HaptiConnect recordings peak at or below 0.985 (-0.13 dBFS) without clipping. Loud transients duck the entire mix with a ~1.3 ms look-ahead and a linear recovery ramp (~0.85 gain units/s, or ~0.6 s from half gain to unity). In BeamNG, where the engine runs near full scale, every gear shift visibly ducks the engine line. OpenShaker uses a matching look-ahead peak limiter.
- **Per-game differences:**
  - Forza Horizon never sets `WheelOnRumbleStrip`, so HaptiConnect plays no kerb buzz in Horizon.
  - Both Forza plugins drive road rumble from suspension velocity in **metres** rather than normalized 0-1 travel, and Horizon adds broadband 37-45 Hz noise.
  - HaptiConnect's BeamNG preset omits wheel slip, shift indicator, ABS and kerbs.
  - Because HaptiConnect cannot attach to current Assetto Corsa EVO builds live, ACE references were recorded via shared-memory replay. Those replays woke HaptiConnect's Competizione plugin alongside ACE, doubling the rendered signal, so ACE reference recordings are scored 3 dB down (one copy's level).

## Chapter 3: fitting and acceptance gates

Each 1.0 profile was fitted in four stages:

1. **Non-negative least-squares initialization.** Render each effect in isolation from the logged telemetry and solve for per-effect gains against HaptiConnect's power spectrogram.
2. **Banded spectrogram optimization with held-out laps.** Refine gains to minimize mean dB error across 10 Hz bands and 50 ms frames plus overall loudness error, holding out at least one drive per game that never enters the fit.
3. **Release gates on two random seeds.** Tuning laps had to improve without regressions on any lap or held-out drive, loudness could not drift, targeted frequency bands had to move toward HaptiConnect, no gain could hit the optimizer's ±20 dB bound, the unit test suite had to pass, and the built-in Demo had to stay well below full scale. Any waived gate (such as hairlines on raw-packet Motorsport refits or sparse crash events) was logged and reviewed by the maintainer.
4. **Windowed per-effect parity checks.** Because whole-lap averages can mask two opposing errors, final rounds measured each effect strictly during the windows where it is active against OpenShaker's full mix in that band, verified by a separate review script on held-out drives. Missing behaviors (limiter, left-channel routing, metre-based suspension, broadband road noise, summed g-forces, reverse mute on shift light) were implemented in engine code rather than approximated with gain tweaks.

## Chapter 4: side by side

Each figure plots HaptiConnect's recorded output (top) and OpenShaker 1.0.0 (bottom) on the same drive, time axis and dB color scale. Held-out drives are used wherever available.

### Forza Motorsport

![Forza Motorsport: HaptiConnect and OpenShaker 1.0.0 on a held-out lap](images/spectrogram_forza_motorsport.png)

Engine sweeps and gear-shift bursts align closely on this held-out lap (never used in tuning). The 41 Hz road rumble remains slightly strong on this car, and the 58 Hz acceleration voice is a pure tone rather than HaptiConnect's wider rumble.

### Forza Horizon

![Forza Horizon: HaptiConnect and OpenShaker 1.0.0 on a held-out Forza Horizon 6 lap](images/spectrogram_forza_horizon.png)

On this held-out Forza Horizon 6 lap, engine pitch, gear shifts and 70 Hz shift-indicator blocks match. Overall level is 1.3 dB quieter because HaptiConnect's acceleration rumble spans 50-70 Hz and boosts rough-surface rumble beyond the 1.0 profile's tone-plus-bed model.

### Assetto Corsa EVO

![Assetto Corsa EVO: HaptiConnect's ACE plugin and OpenShaker 1.0.0 on a held-out drive](images/spectrogram_assetto_corsa_evo.png)

Scored against HaptiConnect's ACE plugin on a held-out drive, engine, gear shifts and road texture match within 0.5 dB overall. OpenShaker's 58 Hz acceleration and 41 Hz road-bed lines appear narrower than HaptiConnect's voices.

### BeamNG.drive

![BeamNG.drive: HaptiConnect and OpenShaker 1.0.0 on the reference drive](images/spectrogram_beamng.png)

At HaptiConnect's native BeamNG loudness, the engine tone (about 95 % of total output energy in this game) matches within 0.1-0.6 dB.

## Chapter 5: what's still different

Measured remaining differences in the 1.0 fitted presets (none masked with gain adjustments; see the top note for 1.1.0 direct oscillator synthesis):

- **Acceleration voice bandwidth.** HaptiConnect spreads acceleration over ~52-72 Hz while the 1.0 profile uses a single tone, reading ~6 dB strong in pure cornering on Motorsport tuning laps (~3 dB on Horizon held-out laps).
- **Forza Motorsport metre-based road rumble.** A metre-based road bed brings the 9,000-rpm car from +9.6 dB to within 1 dB, but stays disabled in the 1.0 Motorsport profile until paired with a broadband acceleration voice.
- **Forza Horizon rough ground, crashes and low-speed bed.** Very rough surfaces play 7-10 dB weaker (one lap in dataset). HaptiConnect also renders Horizon 5 and 6 up to 6-7 dB apart by suspension speed while 1.0 shares one profile. On the four Horizon laps, 11-21 of 40 detected crashes had no matching HaptiConnect hit, wheel slip read ~4 dB weak, wheel lock read ~7 dB weak on held-out laps, and crawl-speed road rumble was too strong.
- **Forza Motorsport in reverse.** HaptiConnect plays a faint 66-74 Hz buzz in reverse (~10.5-11.7 dB difference on sparse samples) where 1.0 mutes the shift indicator.
- **BeamNG rev limiter and Motion Sim levels.** HaptiConnect's ~60 Hz amplitude-modulated rev-limiter buzz is disabled in 1.0.0. Wheel-lock, crash and bump levels could not be verified because HaptiConnect's recording dropped out during those events.
- **Assetto Corsa EVO single-copy reference.** Doubling in the shared-memory replay leaves a 3 dB scoring adjustment, ~8 dB lower cornering response than HaptiConnect, and a 15 dB spread between the two recordings in deep slides.
- **Unisolated Forza Horizon events.** Braking coincided with downshifts on every recorded lap, ABS never activated in telemetry, and Horizon never sets kerb flags.

## The numbers

All figures below come from `Session.report_full` on the initial profile vs. the 1.0.0 profile rendered through the 1.0.0 engine (seed 1; 1.0.0 is deterministic across seeds 1 and 2, while pre-1.0 random-pitch gear shifts vary by up to 0.15 on one lap and 0.07 on held-out means). **Level** is OpenShaker minus HaptiConnect while driving, **Distance** is mean 10 Hz / 50 ms spectral error plus level error (lower is closer), **Corr** is envelope correlation, and **Bands** are energy shares (%) in 15-35 / 35-50 / 50-70 / 70-100 / 100-150 Hz.

| Recording | Profile | Level before -> after | Distance before -> after | Corr (after) | HaptiConnect bands | Our bands (after) |
|---|---|---|---|---|---|---|
| Forza Motorsport lap 1 | forza_motorsport | +0.2 -> -0.2 dB | 3.02 -> 1.77 | 0.77 | 7 / 26 / 26 / 31 / 11 | 4 / 31 / 22 / 31 / 11 |
| Forza Motorsport lap 3 | forza_motorsport | -0.8 -> -0.4 dB | 4.12 -> 2.46 | 0.73 | 5 / 19 / 46 / 23 / 7 | 4 / 36 / 29 / 21 / 10 |
| Forza Motorsport lap 4 | forza_motorsport | +0.2 -> +0.0 dB | 3.00 -> 1.77 | 0.82 | 5 / 24 / 28 / 35 / 8 | 3 / 31 / 23 / 32 / 10 |
| Forza Motorsport lap 5 | forza_motorsport | +0.7 -> -0.2 dB | 3.75 -> 2.01 | 0.79 | 12 / 13 / 27 / 39 / 10 | 10 / 19 / 24 / 37 / 10 |
| Forza Motorsport lap 7 (9000-rpm car) | forza_motorsport | -0.2 -> +0.3 dB | 3.72 -> 2.51 | 0.72 | 5 / 17 / 35 / 27 / 15 | 3 / 37 / 22 / 22 / 16 |
| Forza Motorsport lap 8 (9000-rpm car) | forza_motorsport | -0.3 -> +0.4 dB | 4.63 -> 2.49 | 0.82 | 4 / 8 / 28 / 38 / 21 | 3 / 28 / 18 / 30 / 21 |
| Forza Motorsport lap 6, *held out* | forza_motorsport | +0.4 -> -0.4 dB | 3.48 -> 2.23 | 0.76 | 19 / 15 / 34 / 25 / 6 | 19 / 21 / 29 / 25 / 7 |
| Forza Motorsport lap 2, *held out* | forza_motorsport | +0.8 -> -0.2 dB | 3.77 -> 2.13 | 0.64 | 15 / 26 / 36 / 21 / 3 | 20 / 40 / 16 / 20 / 4 |
| Forza Horizon 5 lap 4 | forza_horizon | -1.2 -> -1.3 dB | 5.00 -> 3.91 | 0.78 | 5 / 7 / 45 / 36 / 7 | 4 / 7 / 41 / 40 / 9 |
| Forza Horizon 5 lap 5 | forza_horizon | +0.1 -> +0.0 dB | 2.53 -> 1.71 | 0.69 | 6 / 9 / 39 / 37 / 9 | 3 / 8 / 48 / 32 / 9 |
| Forza Horizon 5 lap 1, *held out* | forza_horizon | -0.1 -> -0.6 dB | 3.43 -> 3.21 | 0.76 | 3 / 17 / 34 / 35 / 10 | 3 / 18 / 34 / 34 / 11 |
| Forza Horizon 6 lap (FH5 plugin), *held out* | forza_horizon | -1.6 -> -1.3 dB | 4.34 -> 3.11 | 0.73 | 3 / 12 / 53 / 27 / 6 | 3 / 8 / 48 / 34 / 8 |
| Assetto Corsa EVO drive 3 (Evo plugin, one copy) | ace | +4.7 -> +0.4 dB | 8.32 -> 2.31 | 0.62 | 15 / 22 / 21 / 31 / 11 | 14 / 20 / 15 / 34 / 17 |
| Assetto Corsa EVO drive 2 (Evo plugin, one copy), *held out* | ace | +3.2 -> -0.5 dB | 6.57 -> 2.27 | 0.69 | 15 / 19 / 21 / 35 / 11 | 15 / 19 / 19 / 35 / 13 |
| BeamNG.drive drive 1 | beamng | -10.9 -> +0.1 dB | 14.37 -> 1.52 | 0.80 | 20 / 16 / 23 / 30 / 11 | 20 / 16 / 23 / 30 / 12 |
| BeamNG.drive drive 3 (where HaptiConnect played), *held out* | beamng | -8.6 -> +0.6 dB | 12.26 -> 1.87 | 0.62 | 2 / 0 / 4 / 27 / 68 | 2 / 0 / 4 / 24 / 71 |

On held-out drives, spectral distance dropped from 3.62 to 2.18 on Forza Motorsport (and to 2.07 in 1.1.0), 3.88 to 3.16 on Forza Horizon (1.79 in 1.1.0), 6.57 to 2.27 on Assetto Corsa EVO (2.25 in 1.1.0), and 12.26 to 1.87 on BeamNG.drive (1.45 in 1.1.0). Mean held-out loudness error fell from 0.60 to 0.30 dB on Forza Motorsport, 3.2 to 0.5 dB on Assetto Corsa EVO, and 8.6 to 0.6 dB on BeamNG, while staying near 0.9 dB on Forza Horizon due to the 1.0 gaps listed above.

## Generated, not copied

OpenShaker ships no recorded HaptiConnect audio. Gear-shift bursts, collision hits, suspension bumps and kerb cycles are synthesized in code from measured waveform shape, frequency, duration, envelope and harmonic weights (for example, Forza's collision template is a single 20 ms square-wave cycle at 50 Hz). Reference recordings remain local to the test rig.

## Reproduce it with your own recordings

Calibration tools run from a source checkout (see [CALIBRATION.md](CALIBRATION.md)):

- Log a drive: `python -m openshaker --source forza --log sessions/my_drive`
- Replay into HaptiConnect and capture output: `python -m openshaker.replay sessions/my_drive --plugin fm` (`fh5`, `beamng` or `ace` for other games)
- Solve initial gains (NNLS): `python -m openshaker.fit sessions/my_drive_hc --profile <profile>`
- Optimize with a held-out lap: `python -m openshaker.optimize --profile <profile> <recordings...> --holdout <recording> --seed 1`

Scores on this page use `Session.report_full` (full mix with output limiter, 5 ms delay alignment, zero-dropout windows excluded, and ACE recordings scored 3 dB down for the doubled plugin replay).

## Tell us how it feels

OpenShaker was tuned on one ButtKicker PRO rig and a small set of drives. If an effect feels too strong, too weak or missing on your shaker, amplifier or game, **[open a Hardware / feel report](https://github.com/baddo-baddo/OpenShaker/issues/new?template=hardware_feel_report.yml)**. Working-setup reports, bug reports and pull requests are welcome as well.
