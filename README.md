<p align="center">
  <img src="docs/images/logo.png" alt="OpenShaker logo: an orange shaker sending out waves" width="128">
</p>

<h1 align="center">OpenShaker</h1>

<p align="center">
  <b>Game haptics for ButtKicker and other bass shakers.</b><br>
  <i>by baddo &amp; Gemini</i>
</p>

<p align="center">
  <a href="https://github.com/baddo-baddo/OpenShaker/releases/latest"><img src="https://img.shields.io/github/v/release/baddo-baddo/OpenShaker?label=release" alt="Latest release"></a>
  <a href="https://github.com/baddo-baddo/OpenShaker/releases"><img src="https://img.shields.io/github/downloads/baddo-baddo/OpenShaker/total" alt="Total downloads"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/baddo-baddo/OpenShaker" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6" alt="Windows 10 and 11">
</p>

<p align="center">
  <a href="docs/HOW_IT_WAS_TUNED.md"><img src="docs/images/hapticonnect_vs_openshaker.png" width="49%" alt="Spectrograms of HaptiConnect and the OpenShaker 1.0 fitted preset on a held-out Forza Motorsport lap not used in tuning. The engine sweeps, gear shifts and bumps match within 0.2 dB."></a>
  <img src="docs/images/window.png" width="49%" alt="The OpenShaker window while Forza Horizon 5 is driving: the preset, live telemetry, the output level and the fourteen effect sliders">
</p>
<p align="center">
  <sub>Left: HaptiConnect vs. the OpenShaker 1.0 fitted preset on a held-out Forza Motorsport lap (0.2 dB difference;
  <a href="docs/HOW_IT_WAS_TUNED.md">how we tuned it</a>). Right: the OpenShaker window.</sub>
</p>

OpenShaker is a small Windows app that reads live racing-game telemetry (engine revs, gear
changes, bumps, crashes, wheel lock and slip) and turns it into low-frequency audio for your bass shaker.
Forza, Assetto Corsa EVO and BeamNG.drive use their built-in telemetry settings. Trackmania uses
[Openplanet](https://openplanet.dev) (free) with its Data Sender plugin.

## Download and install

1. Download **OpenShaker-Setup-&lt;version&gt;.exe** from the [latest release](../../releases/latest).
   If your browser warns that the file is uncommon, choose **Keep** (in Edge: **... > Keep > Show more > Keep anyway**).
2. Double-click the installer. Because it is not code-signed, Windows may show **"Windows protected your
   PC"**. Click **More info**, then **Run anyway**.
3. Click **Install**. That is the only screen. It needs no administrator rights, and **Start with Windows**
   and a desktop shortcut are ticked by default.

OpenShaker starts automatically when setup finishes and opens its window. Closing the window leaves it
running in the notification area next to the clock. If you do not see the icon, click the **^** arrow
next to the clock, or launch OpenShaker again from the Start menu to reopen the window.

### First run

1. **Turn your shaker's amplifier down.**
2. In the OpenShaker window, choose your shaker **by name** under **Output > Device**, not "(Windows
   default output)". If a shaker is unplugged, Windows switches the default output to your speakers.
3. Press **Test tone** (a 5-second rumble). It plays near peak hit level and ignores the Master slider,
   so raise the amplifier until it feels firm without clattering. Normal driving in Forza is quieter, while
   BeamNG.drive plays near this level most of the time. If you feel nothing, try **Advanced... > Output
   channel** (**Right** or **Both**).
4. Enable telemetry in your game (below) and drive. OpenShaker switches to that game's preset automatically.

### Game setup

| Game | In-game setting |
|---|---|
| **Forza Horizon 5 / 6** | **Settings > HUD and Gameplay > Data Out: On**, IP `127.0.0.1`, port `5555` |
| **Forza Motorsport** | **Settings > HUD and Gameplay > Data Out: On**, IP `127.0.0.1`, port `5555`, format **Car Dash** (not **Sled**, which omits gears and pedals) |
| **Assetto Corsa EVO** | None |
| **Assetto Corsa Competizione, Assetto Corsa** | None *(added in 1.1.0, untested in-game)* |
| **BeamNG.drive** | **Options > Other** > tick **OutGauge** and **Motion Sim**, both set to `127.0.0.1` port `4444` |
| **Trackmania** | Install [Openplanet](https://openplanet.dev) (1.26+), press **F3** in the game, and install **Data Sender** from **Openplanet > Plugin Manager**. OpenShaker starts and configures it automatically ([Trackmania guide](docs/wiki/Trackmania.md)). |

**Forza on an Xbox or another PC:** Set the game's **Data Out** IP to this PC's network address, set
**Advanced... > Forza listen address** to `0.0.0.0`, and allow OpenShaker through Windows Firewall.

## Direct oscillator synthesis

OpenShaker started as an open-source replacement for HaptiConnect, ButtKicker's software
([project history](docs/HOW_IT_WAS_BUILT.md#part-1-why-openshaker-exists)):

- **HaptiConnect does not work with two current games and has had no update since June 2025.**
  - **Assetto Corsa EVO:** The game renamed its shared-memory telemetry pages, so the HaptiConnect plugin receives no data.
  - **Forza Horizon 6:** HaptiConnect has no plugin for this game.
  - Its latest entry in the [ButtKicker release notes](https://thebuttkicker.com/pages/release-notes) is 2.7.0 (27 June 2025, "Adds support for F1 2025").
- **OpenShaker is open source.** The synthesis engine lives in [one MIT-licensed Python file](openshaker/exact.py) that anyone can inspect and extend.

Since version 1.1.0, most effects in the Forza games, the Assetto Corsa games and BeamNG.drive use
**direct oscillator synthesis** ([implementation details](docs/HOW_IT_WAS_BUILT.md#chapter-6-direct-oscillator-synthesis)):

- **Per-frame oscillator synthesis.** Each effect is synthesized directly from live telemetry as a sine, square or triangle oscillator updated on every telemetry frame (~23 ms median gear-shift response vs ~92 ms in HaptiConnect), with a dB-linear strength curve and four-corner mono summing. OpenShaker contains no HaptiConnect code, audio or files, and HaptiConnect is not needed.
- **Closer on held-out recorded laps.** Scored against held-out HaptiConnect lap recordings, direct oscillator synthesis improved spectral distance across all four measured games compared with the 1.0 fitted presets (Forza Motorsport `2.18 -> 2.07`, Forza Horizon `3.16 -> 1.79`, Assetto Corsa EVO `2.27 -> 2.25`, BeamNG.drive `1.85 -> 1.45`). Untick **Advanced... > Direct oscillator effects** to switch back to the 1.0 fitted presets.

## Built with AI, open to feedback

OpenShaker was designed, measured and coded with **Gemini**, Google's AI assistant, under the
maintainer's direction and testing on a ButtKicker PRO rig. Both the 1.0 fitted presets and the 1.1 direct
oscillator effects were scored against recorded HaptiConnect laps and tested in-game
([how OpenShaker was tuned](docs/HOW_IT_WAS_TUNED.md)).

[![Spectral distance between the 1.0 fitted presets and HaptiConnect for each game across tuning iterations, evaluated on held-out drives not used in the final fits.](docs/images/improvement.png)](docs/HOW_IT_WAS_TUNED.md)

Bug reports and hardware feel reports are welcome. **[Open an issue](https://github.com/baddo-baddo/OpenShaker/issues/new/choose)**, or pick **Send feedback / report a bug** in the tray menu. Nothing is sent automatically. Check any log from `%APPDATA%\OpenShaker\logs` before attaching it, as file paths can contain your Windows user name.

**Privacy:** OpenShaker only contacts GitHub to check for updates (30 seconds after startup and then once a day, sending only the app name and version) and to download the installer when you click **Update now** (or enable automatic updates). **Advanced... > Check for updates** disables all network requests. Game telemetry never leaves your PC.

## Documentation

The **[OpenShaker guide](docs/wiki/README.md)** covers every feature in single-topic pages:

1. **[Getting started](docs/wiki/Installing-OpenShaker.md):** installation, game setup and checking status.
2. **[Games](docs/wiki/Forza-Motorsport.md):** Forza Motorsport, Forza Horizon 5 and 6, Assetto Corsa EVO, BeamNG.drive and Trackmania.
3. **[Effects](docs/wiki/Effects-Overview.md):** all 14 effects and per-game support.
4. **[Using OpenShaker](docs/wiki/The-Main-Window.md):** main window, tray menu, presets, Advanced settings, startup and updates.
5. **[Your hardware](docs/wiki/Shakers-Amplifiers-and-Channels.md):** shakers, amplifiers, channels and safety.
6. **[Help](docs/wiki/Troubleshooting.md):** troubleshooting, FAQ and glossary.
7. **[Behind the scenes](docs/HOW_IT_WAS_BUILT.md):** build history and [HaptiConnect tuning benchmarks](docs/HOW_IT_WAS_TUNED.md).

Release history: [CHANGELOG.md](docs/CHANGELOG.md).
Developer docs: [DEVELOPMENT.md](docs/DEVELOPMENT.md), [CALIBRATION.md](docs/CALIBRATION.md) and [CONTRIBUTING.md](.github/CONTRIBUTING.md).

## Using OpenShaker

- **Left-click** the tray icon to open the window, or **right-click** it for status, Haptics on, Test tone, Start with Windows, the settings folder, Send feedback and Quit. Closing the window hides OpenShaker to the tray. **Quit** exits completely.
- **Haptics on** (top of the window and in the tray menu) starts or stops haptics. Switching it off stops audio, frees all game ports for other apps, turns the tray icon grey, and persists across restarts until you tick it again or press **Restart haptics**.
- Each game has its own **preset** with an on/off box and **strength** slider per effect (`100 %` = calibrated level). Changes save automatically.
- Click anywhere on a slider to jump there, or click the number next to a slider (or Master) to type a percentage (`Enter` or click away to apply, `Esc` to cancel, `Ctrl+Z` to undo, [all keyboard shortcuts](docs/wiki/The-Main-Window.md#keyboard-shortcuts-undo-and-right-click-menus)).
- **Direct oscillator effects** (on by default since 1.1.0) synthesize most effects in Forza, Assetto Corsa and BeamNG.drive directly per frame. Because strength scales the full dB span, small slider steps produce large level changes. Untick **Advanced... > Direct oscillator effects** for the 1.0 fitted presets ([Effects overview](docs/wiki/Effects-Overview.md#direct-oscillator-effects)).
- **Surface feel**, **Landings** and **Turbo & reactor boost** play only in Trackmania, the only game that reports surfaces, jumps and boosts. **Grip limit warning** is enabled by default in Trackmania (pulsing before a slide on dirt, grass, sand, snow, ice and wet roads, while staying quiet on tarmac) and can be ticked in other games.
- **Master** sets overall volume across all presets and persists across restarts. Each game matches HaptiConnect's native loudness, so BeamNG.drive runs much stronger than Forza. Set your amplifier with the loudest game you play.
- **Demo** loops a quieter 24-second scripted drive (gears, kerb, lock-up, wheelspin, bump, crash and ABS) through the active preset so you can test without a game. Pick **Games** to return to live telemetry.
- **Output channel** (`Advanced...`): **Left** is the default (matching HaptiConnect, with the right channel silent). Pick **Right** for a right-channel amplifier input, or **Both** for two shakers (note that **Both** can play up to 6 dB stronger on summing shakers such as the ButtKicker PRO).
- **Updates:** Once a day OpenShaker checks GitHub Releases. Available updates show a red **!** on the tray icon and an in-window bar (**Update now**, **What's new**, **Skip this version**) with no pop-ups. **Update now** downloads the release installer over HTTPS, verifies GitHub's published SHA-256 digest, installs per-user and restarts OpenShaker. **Automatic updates** are off unless you opt in, and run only while the window is closed and no game has sent telemetry for 5 minutes.
- **Uninstall:** Windows **Settings > Apps > Installed apps > OpenShaker** (prompts before deleting your saved settings).

## Safety

- **Start low** and raise amplifier gain gradually.
- **Back off if the shaker clatters, bottoms out or distorts**, which can damage the shaker, amplifier or seat mount.
- **Low frequencies carry through floors and walls.** Consider neighbours and downstairs rooms.
- **Select your shaker by name** under **Output > Device**. Named devices never fall back to your speakers if unplugged, and reconnect automatically when plugged back in.

## Tested hardware and software

Tested during development in September 2026:

- **Shaker:** ButtKicker PRO (USB-C, VID `33A1`, PID `52DA`, `"Speakers (ButtKicker PRO)"` in WASAPI shared mode at 48 kHz).
- **PC:** Windows 11 Pro for Workstations 25H2 (build 26200.9445).
- **Calibration reference:** HaptiConnect 2.7.0.

| Game | Version | 1.0 fitted-preset benchmark |
|---|---|---|
| Forza Motorsport | Microsoft Store 1.859.7102.0 | **Live:** 8 laps compared against HaptiConnect, all within 0.4 dB, including 2 held-out laps (-0.4 and -0.2 dB) |
| Forza Horizon 5 / 6 | Steam, September 2026 | **Live:** 3 FH5 laps and 1 FH6 lap compared against HaptiConnect (0 to 1.3 dB quieter overall) |
| Assetto Corsa EVO | Steam Early Access, September 2026 | **Live and felt:** 2 drives compared via shared-memory replay against HaptiConnect's ACE plugin (+0.4 and -0.5 dB at single-copy level) |
| BeamNG.drive | 0.39.4.0 | **Live:** 2 drives compared against HaptiConnect (+0.1 and +0.6 dB). Crash, bump and wheel-lock levels unverified due to HaptiConnect recording dropouts |
| Trackmania | Steam, Openplanet 1.28.0 + Data Sender 2.0.0 | **Live and felt:** 2 drives felt and 1 logged (Stadium car). Loose-surface grip limits are initial estimates |

Since version 1.1.0, direct oscillator effects play by default and score closer on the same held-out lap recordings (`FM 2.18 -> 2.07`, `FH 3.16 -> 1.79`, `ACE 2.27 -> 2.25`, `BeamNG 1.85 -> 1.45`).

## Should also work (untested)

To Windows, a bass shaker is a standard audio endpoint, so any shaker driven by a Windows sound output should work:

- Other ButtKicker models through their amplifiers (Gamer Plus, Gamer PRO, LFE, Advance).
- Other bass shakers on any amplifier (Dayton Audio BST-1 or TT25, AuraSound AST-2B-4).
- Line/headphone out, USB DAC, optical or HDMI audio feeding a shaker amplifier.
- Windows 10 (64-bit).
- Assetto Corsa Competizione (same telemetry and effects as Assetto Corsa EVO) and Assetto Corsa (basic effects), each with its own preset.
- Forza Horizon 4 (same UDP packet format as Forza Horizon 5).

When using another shaker or amplifier, pick the output **by name** under **Output > Device**, match **Advanced... > Output channel** (**Left**, **Right** or **Both**) to your amplifier wiring, and set your amplifier gain with **Test tone** from low volume. OpenShaker uses WASAPI shared mode and does not lock out other apps. See [Shakers, amplifiers and channels](docs/wiki/Shakers-Amplifiers-and-Channels.md), and **[open a hardware feel report](https://github.com/baddo-baddo/OpenShaker/issues/new/choose)** if you test another setup.

## What about SimHub?

[SimHub](https://www.simhubdash.com/) drives bass shakers via its ShakeIt module alongside dashboards, motion rigs, wind and LEDs. OpenShaker is a single-purpose tray app calibrated to match HaptiConnect out of the box with zero effect authoring, and includes built-in effects for Trackmania (2020) (which [SimHub's supported games list](https://www.simhubdash.com/supported-games/) did not include as of September 2026, listing only Trackmania 2 and Trackmania Turbo). If SimHub already fits your rig, keep using it.

## Troubleshooting

**"Windows protected your PC" when running the installer.** The installer is not code-signed. Click **More info**, then **Run anyway**.

**"output device '...' is not connected".** Pick your shaker under **Output > Device**. USB shakers can take a few seconds to enumerate at boot. OpenShaker retries every 15 seconds.

**"... stopped playing (unplugged or switched off?)"** The shaker disconnected during playback. Reconnect or power it on and OpenShaker recovers automatically (retrying every 3 seconds for the first minute, then every 15 seconds), or click **Restart haptics** immediately.

**Nothing plays and the tray icon is grey.** Tick **Haptics on** in the window or tray menu.

**Running, but the shaker is quiet.** Press **Test tone**, check **Advanced... > Output channel** (**Right** or **Both**), check the Windows volume for that audio endpoint, and confirm the amplifier is powered on.

**"cannot bind UDP 5555" (or 4444).** Another app (such as HaptiConnect or SimHub) holds that UDP port. Close the other app, or change the port in both the game and **Advanced...**.

**No game detected.** Verify the game's setting in [Game setup](#game-setup). The Telemetry box shows per-listener status, including which BeamNG checkbox is missing or whether Trackmania is waiting for Data Sender.

**Trackmania: "Data Sender is full".** Raise **TCP max clients** (default 8) in **Openplanet > Settings > Data Sender > TCP Server**.

**Trackmania: "refuses control commands".** Tick **Allow external control commands** on Data Sender's **TCP Server** tab, or start the service manually on its **General** tab and tick **Start service on plugin load**.

**Window does not open.** Check `gui_error.log` in `%APPDATA%\OpenShaker\logs`. To reset all settings, quit OpenShaker and delete `%APPDATA%\OpenShaker\config.json`.

## How it was built

- **Telemetry readers.** Forza, BeamNG.drive and Trackmania (via Data Sender) stream live car telemetry over localhost sockets, and the Assetto Corsa games publish shared memory. OpenShaker normalizes each game into one common frame.
- **Audio synthesis.** Each effect (engine, gear shift, bumps, kerbs, collisions, g-force rumble, wheel lock/slip, ABS, shift indicator, plus Trackmania surface/landing/boost/grip effects) synthesizes low-frequency waveforms mixed into a look-ahead peak limiter and sent to your shaker's audio endpoint.
- **1.0 recording-fitted presets.** Because HaptiConnect had no update after v2.7.0 (June 2025) and showed variable shift latency on Forza, we captured HaptiConnect's digital output on logged laps and fitted OpenShaker's synthesized templates against those recordings without shipping any recorded audio clips. Held-out loudness matched within 0.4 dB on Forza Motorsport, 0.5 dB on Assetto Corsa EVO, 0.6 dB on BeamNG.drive, and 0 to 1.3 dB on Forza Horizon ([HOW_IT_WAS_TUNED.md](docs/HOW_IT_WAS_TUNED.md)).
- **1.1 direct oscillator synthesis.** Version 1.1.0 updates analytic sine, square and triangle oscillators on every telemetry frame with a dB-linear strength law ([Direct oscillator synthesis](#direct-oscillator-synthesis)), scoring closer than the 1.0 fitted presets across all four measured games while keeping the 1.0 presets available under **Advanced... > Direct oscillator effects**.

## For developers

Run from source (Python 3.10+, tested with 3.13):

```powershell
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python openshaker\app.pyw
```

Run `.venv\Scripts\python -m openshaker --help` for CLI flags (`--list-devices`, `--demo`, `-v`). Source runs share `%APPDATA%\OpenShaker` and register a Start menu shortcut on first launch if none exists. If enabling **Start with Windows** from a venv opens a console at sign-in, run `.venv\Scripts\python -m openshaker.autostart repair` to replace the venv's `pythonw.exe` launcher stub. Use `OpenShaker.exe --quit` (or `.venv\Scripts\python -m openshaker.gui --quit`) to stop a running tray instance before running scripts that bind the game ports.

Run the test suite:

```powershell
.venv\Scripts\python -m unittest discover -s tests
```

Build the installer (requires 64-bit [Python 3.13](https://www.python.org/downloads/) matching `installer/constraints.txt` and [Inno Setup 6](https://jrsoftware.org/isdl.php)): run `installer\build.bat` to create a clean build venv, regenerate `installer/THIRD-PARTY-NOTICES.txt`, bundle via PyInstaller (`installer/OpenShaker.spec`), and compile `dist\OpenShaker-Setup-<version>.exe`.

Developer references: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) (architecture) and [docs/CALIBRATION.md](docs/CALIBRATION.md) (recording and fitting tools, using `docs/requirements-dev.txt`).

## Disclaimer and license

OpenShaker is an independent project and is **not affiliated with, endorsed by or supported by The
Guitammer Company (ButtKicker, HaptiConnect), Microsoft (Forza, Xbox, Windows), Kunos Simulazioni
(Assetto Corsa), BeamNG GmbH (BeamNG.drive), Nadeo or Ubisoft (Trackmania), Valve (Steam), Openplanet,
the author of the Openplanet Data Sender plugin, SimHub, Google, or any other game, software,
shaker or amplifier maker named here**. All product names are trademarks of their respective owners.
Gemini, an AI model made by Google, is credited as co-author for its development work. Google does
not publish or support OpenShaker.

Released under the [MIT License](LICENSE). Bundled open-source components and their full license texts
are listed in [THIRD-PARTY-NOTICES.txt](installer/THIRD-PARTY-NOTICES.txt).
