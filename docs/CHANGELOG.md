# Changelog

All notable changes to OpenShaker are listed here. Versions follow [semantic versioning](https://semver.org/).

## [1.1.0] - 2026-12-27

### Added
- **Direct oscillator effects, on by default** in the Forza games, the Assetto Corsa games and
  BeamNG.drive.
  - Synthesizes clean sine, square and triangle oscillator voices updated on every telemetry frame,
    with a dB-linear strength law and four-corner mono summing, replacing the 1.0 curve-fitted
    approximations. Refer to [Direct oscillator synthesis](../README.md#direct-oscillator-synthesis)
    in the README.
  - Scored against held-out lap recordings, direct oscillator synthesis improved spectral distance
    over the 1.0 fitted presets across every game (Forza Motorsport `2.18 -> 2.07`, Forza Horizon
    `3.16 -> 1.79`, Assetto Corsa EVO `2.27 -> 2.25`, BeamNG.drive `1.85 -> 1.45`), with ~23 ms
    median live gear-shift latency.
  - Effects played by the direct oscillator engine:
    - Forza Motorsport, Forza Horizon 5 and 6: Engine RPM, Gear shift, Wheel lock, Wheel slip,
      Suspension bumps, Kerbs / rough road, Collisions, G-force rumble and the Shift indicator.
    - Assetto Corsa EVO and Competizione: Engine RPM, Gear shift, Wheel lock, Wheel slip, ABS pulse,
      Suspension bumps, Collisions and G-force rumble.
    - Assetto Corsa: Engine RPM, Gear shift, Wheel lock, Wheel slip, Suspension bumps, Kerbs / rough
      road (off-track tyre dirt texture), Collisions and G-force rumble.
    - BeamNG.drive: Engine RPM, Gear shift and Wheel lock. With Motion Sim on, also Suspension bumps,
      Collisions and G-force rumble.
  - The fitted presets play all remaining effects in these games, and all effects in Trackmania.
  - **Advanced... > Direct oscillator effects**: Untick this box to use the 1.0 fitted presets for
    all games.
  - **For these effects, a small slider movement makes a large change.** 100 % is the calibrated
    level, as before, and the slider scales the full dB range of the effect - move it in small steps.
    The output limiter continues to keep the signal below full scale.
  - OpenShaker schedules each telemetry frame 10 ms after arrival at its exact sample offset, rather
    than sampling only the newest frame once per 10 ms audio block.
- **OpenShaker identifies Assetto Corsa Competizione and Assetto Corsa as separate games.** Each
  game has its own preset.
  - Competizione sends the same data as Assetto Corsa EVO and gets the same effects.
  - Assetto Corsa sends less data (no ABS pulse) and reads the car's rev limit from its static page.
  - Neither game has had a live rig test yet; if you drive them,
    [send your results](https://github.com/baddo-baddo/OpenShaker/issues/new/choose).
- **A preset "Other games (untuned)"** for any source without a dedicated preset.
- **Undo and redo** for strengths, on/off switches, Master and **Reset preset to calibrated**:
  Ctrl+Z, and Ctrl+Y or Ctrl+Shift+Z.
- **Keyboard shortcuts** for window actions (Ctrl+E Haptics on, Ctrl+T Test tone, Ctrl+, Advanced,
  and more in the guide).
- **Right-click menus:** on the name, number or bar of an effect (on/off, 100 %, undo, reset), on the
  Master number (100 %) and on an empty part of the Telemetry frame (copy the readouts).
- **The window remembers its dimensions and position.**
- In the Advanced dialog, Enter is OK and Esc is Cancel.

### Changed
- **Shorter, consistent labels in the window and tray:**
  - The tray shows the preset's display name (for example `Preset: Forza Horizon 5`) instead of the
    profile folder name.
  - The window shows the output level in `dBFS`, matching the tray.
  - The source line for the three Assetto Corsa games reads `Assetto Corsa (shared memory)`.
  - In the Advanced dialog, two labels read `Assetto Corsa` instead of `ACE`.
- **Proportional output-limiter release:** after a signal far above full scale, the output limiter
  recovers at a steady output rate (~0.85/s) instead of snapping back in a few milliseconds.
- **OpenShaker reserves ~480 MB less memory** (~30 MB vs ~510 MB on a 16-thread CPU) by limiting
  NumPy's OpenBLAS pool to one thread in the app; audio output is byte-identical.
- For developers: calibration tools can pack BeamNG telemetry in the sensor sign/gravity convention
  (`outgauge_mod`), and profile-fitting tools always measure the fitted presets (`exact=False`).

## [1.0.3] - 2026-09-28

### Fixed
- **A failed automatic update is not tried again and again.**
  - If the installer brought the old version back, or the download or install failed, that version is no
    longer installed automatically, not even after a restart. The bar says so, and **Update now** still
    works. A newer version is tried automatically again.
  - A network problem only postpones the automatic update by 10 minutes.
- **Switching automatic updates or the update check off during an automatic download** now stops it
  before anything is installed.
- **Automatic updates wait while OpenShaker's window is open** (or a test tone plays), so they never close
  it under you.
- They also wait when OpenShaker runs with `--no-start` or without its tray icon.
- **After "No" to the Update now question**, an automatic update keeps waiting for a quiet moment
  instead of until the next day.
- **The start after an automatic update shows no "device not found" notification.**

### Changed
- When a game starts (or you open the window) during an automatic update's download, the checked
  download is kept and installed at the next quiet moment, instead of being downloaded again.
- A wider or taller window now spreads the telemetry readouts, sliders and level bars instead of leaving
  empty space. The default size is unchanged.
- The privacy notes and the guide describe the update check more exactly: at every start, then daily.

## [1.0.2] - 2026-09-28

### Added
- **Automatic updates, off by default.** Nothing installs by itself unless you say so.
  - The first time an update is found, the update bar also asks once: "Install updates automatically
    when no game is running?" **Yes** switches them on and **No** leaves them off. **Update now** or
    **Skip this version** count as an answer too.
  - Change it any time under **Advanced... > Install updates automatically**.
  - When they are on, OpenShaker waits until there is no supported game running on this PC and no game data for 5 minutes. It then
    downloads, checks and installs the update exactly as **Update now** does, and comes back in the
    tray; the window says it updated itself.
  - A skipped version is never installed automatically, and a failed automatic update falls back to the
    bar ([how updating works](wiki/Start-With-Windows-Updates-and-Uninstalling.md#automatic-updates)).

### Changed
- The installer's only button now reads **Install** instead of **Next**.
- **Update now** checks the installer against the SHA-256 that GitHub itself publishes for each release
  file, instead of a separate `.sha256` file. If GitHub lists none, nothing is downloaded and the bar
  points to the release page. From 1.0.0 or 1.0.1, install 1.0.2 once by hand: their updaters don't
  offer it.

## [1.0.1] - 2026-09-28

### Added
- **Update check with one-click update.** Once a day OpenShaker asks GitHub whether a newer version
  exists. There are no pop-ups: the tray icon gets a small "!", the tray menu an **Update to X.Y.Z**
  item and the window a bar with **Update now**, **What's new** and **Skip this version**.
  - **Update now** downloads the installer from the GitHub release, checks its size and SHA-256,
    installs it and starts OpenShaker again, without an administrator prompt.
  - Nothing is downloaded before you click it.
  - Switch the check off under **Advanced... > Check for updates**
    ([how updating works](wiki/Start-With-Windows-Updates-and-Uninstalling.md#updating)).

### Changed
- The window no longer opens about 1,480 px wide: the status and game-source lines wrap at the window's
  width, and the sources are listed one per line.
- The installer includes Python's `ssl` module (OpenSSL) for the update check's HTTPS request.
- Run over an installed copy, the installer's two boxes start from what you have now (Start with
  Windows, desktop shortcut), and unticking one removes it. If the installer is cancelled or stops after
  closing OpenShaker, it starts OpenShaker again.

## [1.0.0] - 2026-09-28

The first public release.

### Games
- **Forza Motorsport, Forza Horizon 5 and Forza Horizon 6** through the games' own Data Out telemetry
  (Horizon 5 and 6 are told apart by the running game).
- **Assetto Corsa EVO** through its shared memory - nothing to set up.
- **BeamNG.drive** through its built-in OutGauge and Motion Sim outputs - no mod.
- **Trackmania** through Openplanet's Data Sender plugin, with Trackmania-only effects: surface feel,
  landings, turbo and reactor boost, and a grip-limit warning.

### Feel
- Engine, gear shifts, shift light, wheel lock and slip, ABS, road rumble, kerbs, crashes and
  acceleration, tuned to match HaptiConnect 2.7.0's output on recorded laps
  ([how it was tuned](HOW_IT_WAS_TUNED.md)). The short hits are generated from measured numbers;
  no recorded audio is included.
- One preset per game with a strength slider for every effect; the preset follows the game you drive.
- An output limiter, left-channel output by default (Right or Both selectable) and a quieter Demo mode.

### App
- Lives in the tray, starts with Windows if you like, and recovers by itself when the shaker is
  unplugged and plugged back in.
- Plays to the shaker you pick by name, so an unplugged shaker never falls back to your speakers.
- One-screen installer without administrator rights; clean uninstall.
- **Send feedback / report a bug** in the tray menu, and issue forms for bugs, feel reports and ideas.

[1.1.0]: https://github.com/baddo-baddo/OpenShaker/releases/tag/v1.1.0
[1.0.3]: https://github.com/baddo-baddo/OpenShaker/releases/tag/v1.0.3
[1.0.2]: https://github.com/baddo-baddo/OpenShaker/releases/tag/v1.0.2
[1.0.1]: https://github.com/baddo-baddo/OpenShaker/releases/tag/v1.0.1
[1.0.0]: https://github.com/baddo-baddo/OpenShaker/releases/tag/v1.0.0
