# Changelog

All notable changes to OpenShaker are listed here. Versions follow [semantic versioning](https://semver.org/).

## [1.1.0] - 2026-12-27

### Added
- **Direct oscillator effects (on by default)** in the Forza games, the Assetto Corsa games and BeamNG.drive.
  - Synthesizes sine, square and triangle oscillator voices updated on every telemetry frame with a dB-linear strength law and four-corner mono summing, replacing the 1.0 curve-fitted approximations ([Direct oscillator synthesis](../README.md#direct-oscillator-synthesis)).
  - Improved spectral distance over the 1.0 fitted presets across all four measured games on held-out lap recordings (Forza Motorsport `2.18 -> 2.07`, Forza Horizon `3.16 -> 1.79`, Assetto Corsa EVO `2.27 -> 2.25`, BeamNG.drive `1.85 -> 1.45`), with ~23 ms median gear-shift latency.
  - Effects played by the direct oscillator engine:
    - Forza Motorsport, Forza Horizon 5 and 6: Engine RPM, Gear shift, Wheel lock, Wheel slip, Suspension bumps, Kerbs / rough road, Collisions, G-force rumble and Shift indicator.
    - Assetto Corsa EVO and Competizione: Engine RPM, Gear shift, Wheel lock, Wheel slip, ABS pulse, Suspension bumps, Collisions and G-force rumble.
    - Assetto Corsa: Engine RPM, Gear shift, Wheel lock, Wheel slip, Suspension bumps, Kerbs / rough road (off-track tyre dirt texture), Collisions and G-force rumble.
    - BeamNG.drive: Engine RPM, Gear shift and Wheel lock, plus Suspension bumps, Collisions and G-force rumble when Motion Sim is enabled.
  - The 1.0 fitted presets play all remaining effects in these games, and all effects in Trackmania. Untick **Advanced... > Direct oscillator effects** to use the 1.0 fitted presets for everything.
  - Because direct oscillator sliders scale the full dB range (`100 %` = calibrated level), adjust them in small steps. The output limiter still caps peaks below full scale.
  - Telemetry frames are scheduled 10 ms after arrival at their exact sample offset instead of sampling once per 10 ms audio block.
- **Dedicated presets for Assetto Corsa Competizione and Assetto Corsa** (both untested in-game; [send feel reports](https://github.com/baddo-baddo/OpenShaker/issues/new/choose)).
  - Competizione shares Assetto Corsa EVO's telemetry layout and full effect set.
  - Original Assetto Corsa reads the car's rev limit from its static shared-memory page and omits ABS pulse.
- **"Other games (untuned)" preset** for sources without a dedicated preset.
- **Undo and redo** (`Ctrl+Z`, `Ctrl+Y`, `Ctrl+Shift+Z`) for strengths, on/off switches, Master and **Reset preset to calibrated**.
- **Keyboard shortcuts** (`Ctrl+E` Haptics on, `Ctrl+T` Test tone, `Ctrl+,` Advanced, plus window/preset shortcuts).
- **Right-click menus** on effect rows (on/off, 100 %, undo, reset), on the Master percentage (100 %), and in the Telemetry box (copy readouts).
- **Saved window size and position** across restarts, plus `Enter` / `Esc` bindings in the Advanced dialog.

### Changed
- **Window and tray labels:**
  - Tray shows the preset's display name (`Preset: Forza Horizon 5`) instead of the profile folder name.
  - Window shows output level in `dBFS`, matching the tray.
  - Assetto Corsa source status and Advanced labels read `Assetto Corsa` instead of `ACE`.
- **Proportional output-limiter release:** after peaks far above full scale, limiter gain recovers proportionally (~0.85/s of output level) instead of snapping back in milliseconds.
- **~480 MB lower memory footprint** (~30 MB vs ~510 MB on a 16-thread CPU) by capping NumPy's OpenBLAS thread pool to 1 thread in the GUI app, with byte-identical audio output.
- Calibration tools support BeamNG's `outgauge_mod` sign/gravity convention, and profile-fitting tools pin `exact=False`.

## [1.0.3] - 2026-09-28

### Fixed
- **Failed automatic updates no longer retry in a loop.** A version whose download or installer run fails is skipped for automatic install (even across restarts) while leaving **Update now** available. Transient network errors retry after 10 minutes.
- **Turning off automatic updates or update checks mid-download** aborts before installation.
- **Automatic updates wait while the window is open**, while a test tone plays, or when running with `--no-start` or `--no-tray`.
- **Declining "Update now"** re-arms automatic update waiting instead of deferring for 24 hours.
- **Suppressed false "device not found" tray toast** on the relaunch immediately after an automatic update.

### Changed
- Verified automatic-update downloads are cached if a game starts or the window opens mid-download, and installed at the next idle window without re-downloading.
- Resizing the window stretches telemetry readouts, sliders and level meters instead of leaving blank margin.
- Clarified update-check timing in docs (30 seconds after startup, then daily).

## [1.0.2] - 2026-09-28

### Added
- **Opt-in automatic updates (off by default).**
  - On the first detected update, a bar line asks once: *"Install updates automatically when no game is running?"* (**Yes** / **No**, or answered implicitly by **Update now** / **Skip this version**). Configurable anytime under **Advanced... > Install updates automatically**.
  - When enabled, OpenShaker waits until no supported game process is running, no telemetry has arrived for 5 minutes, and the window is closed, then verifies and installs the update silently and restarts into the tray ([automatic updates guide](wiki/Start-With-Windows-Updates-and-Uninstalling.md#automatic-updates)).

### Changed
- Installer action button reads **Install** instead of **Next**.
- **Update now** verifies the installer against GitHub's release asset `digest` (`sha256:...`) instead of fetching a separate `.sha256` file. Versions 1.0.0 and 1.0.1 require a one-time manual update to 1.0.2+.

## [1.0.1] - 2026-09-28

### Added
- **Daily GitHub update check and one-click update.** Marks the tray icon with a red `!`, adds **Update to X.Y.Z** to the tray menu, and shows a non-intrusive bar in the window (**Update now**, **What's new**, **Skip this version**). Can be disabled under **Advanced... > Check for updates** ([updating guide](wiki/Start-With-Windows-Updates-and-Uninstalling.md#updating)).

### Changed
- Wrapped long status and listener lines to the window width instead of opening ~1,480 px wide.
- Bundled Python's `ssl` module for HTTPS update checks.
- Installer checkboxes reflect existing Start with Windows and desktop-shortcut state when upgrading, and restart OpenShaker if an upgrade is cancelled after closing the app.

## [1.0.0] - 2026-09-28

Initial public release.

### Games
- **Forza Motorsport, Forza Horizon 5 and Forza Horizon 6** via built-in UDP Data Out (Horizon 5 and 6 distinguished by running process).
- **Assetto Corsa EVO** via shared memory (zero in-game setup).
- **BeamNG.drive** via built-in OutGauge and Motion Sim UDP telemetry (no game mod).
- **Trackmania** via Openplanet's Data Sender plugin, including surface feel, landings, turbo/reactor boost and loose-surface grip warning.

### Feel
- Synthesized engine, gear shift, shift indicator, wheel lock/slip, ABS, suspension bumps, kerbs, collisions and g-force rumble fitted against HaptiConnect 2.7.0 recordings ([HOW_IT_WAS_TUNED.md](HOW_IT_WAS_TUNED.md)), with zero recorded audio clips shipped.
- Per-game presets with automatic game switching, per-effect 0-200 % strength sliders, look-ahead peak limiter, selectable output channel (**Left**, **Right**, **Both**) and Demo mode.

### App
- System-tray app with optional Start with Windows, named-device binding (never falls back to speakers), automatic USB unplug/replug recovery, per-user single-screen installer, and GitHub issue templates.

[1.1.0]: https://github.com/baddo-baddo/OpenShaker/releases/tag/v1.1.0
[1.0.3]: https://github.com/baddo-baddo/OpenShaker/releases/tag/v1.0.3
[1.0.2]: https://github.com/baddo-baddo/OpenShaker/releases/tag/v1.0.2
[1.0.1]: https://github.com/baddo-baddo/OpenShaker/releases/tag/v1.0.1
[1.0.0]: https://github.com/baddo-baddo/OpenShaker/releases/tag/v1.0.0
