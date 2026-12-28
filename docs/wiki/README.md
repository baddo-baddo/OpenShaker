# OpenShaker guide

This guide covers **OpenShaker**, a free Windows app by baddo & Gemini that turns live racing-game telemetry into low-frequency audio for a ButtKicker or other bass shaker. OpenShaker runs in the notification area (system tray) and plays automatically whenever a supported game sends data.

Start with [Installing OpenShaker](Installing-OpenShaker.md) to read in order (each page links to the next at the bottom).

## 1. Getting started

- **[Installing OpenShaker](Installing-OpenShaker.md):** download, SmartScreen prompt, single-screen installer and first-run amplifier check.
- **[Setting up your games](Setting-Up-Your-Games.md):** per-game telemetry settings, port sharing with other apps, and Xbox or second-PC setup.
- **[Is it working?](Is-It-Working.md):** status messages, tray icon states, automatic preset switching, pauses/menus and Demo mode.

## 2. Games

- **[Forza Motorsport](Forza-Motorsport.md):** Data Out (**Car Dash** format) and per-effect behavior.
- **[Forza Horizon 5 and 6](Forza-Horizon-5-and-6.md):** shared packet layout, separate presets and process detection.
- **[Assetto Corsa EVO](Assetto-Corsa-EVO.md):** zero-setup shared memory, plus Competizione and original Assetto Corsa.
- **[BeamNG.drive](BeamNG-Drive.md):** OutGauge and Motion Sim setup and per-effect behavior.
- **[Trackmania](Trackmania.md):** Openplanet Data Sender setup, Trackmania-specific effects, drive-log tuning and known limits.

## 3. Effects

- **[Effects overview](Effects-Overview.md):** all 14 effects at a glance, the full effect-by-game support table,
  why some effects are silent, what the strength slider does, and how the mix is kept safe.
- **[Engine and gears](Engine-and-Gears.md):** Engine RPM, Gear shift and Shift indicator.
- **[Road and suspension](Road-and-Suspension.md):** Suspension bumps, Kerbs / rough road and Surface feel.
- **[Grip and braking](Grip-and-Braking.md):** Wheel lock, Wheel slip / slide, ABS pulse and Grip limit warning.
- **[Impacts and forces](Impacts-and-Forces.md):** Collisions, G-force rumble, Landings and Turbo & reactor boost.

## 4. Using OpenShaker

- **[The main window](The-Main-Window.md):** every control, top to bottom.
- **[The tray menu](The-Tray-Menu.md):** each item of the right-click menu, and the notifications.
- **[Presets and strengths](Presets-and-Strengths.md):** one preset per game, saving, and going back to the
  calibrated levels.
- **[Advanced settings](Advanced-Settings.md):** the Advanced dialog, the settings file and logs, and the
  command-line options.
- **[Start with Windows, updates and uninstalling](Start-With-Windows-Updates-and-Uninstalling.md):** what each
  of these does and keeps.

## 5. Your hardware

- **[Shakers, amplifiers and channels](Shakers-Amplifiers-and-Channels.md):** which outputs and shakers work, the
  output channel, two shakers, and re-plugging.
- **[Safety](Safety.md):** setting the level, how loud each game plays, and what protects the output.

## 6. Help

- **[Troubleshooting](Troubleshooting.md):** symptoms and messages, their cause and the fix.
- **[FAQ](FAQ.md):** short answers to common questions.
- **[Glossary](Glossary.md):** the words this guide uses.

## 7. Behind the scenes

- **[How it was built](../HOW_IT_WAS_BUILT.md):** development timeline, technical issues and fixes.
- **[How it was tuned](../HOW_IT_WAS_TUNED.md):** HaptiConnect loopback benchmarks, spectrograms and held-out lap scores.
- **[Development notes](../DEVELOPMENT.md)** and **[calibration tools](../CALIBRATION.md):** architecture and fitting scripts.
- **[Contributing](../../.github/CONTRIBUTING.md):** feel reports, bug reports and pull requests.

## Feedback

Open the [feedback page](https://github.com/baddo-baddo/OpenShaker/issues/new/choose) to file a **Bug report**, **Idea / feature request** or **Hardware / feel report**, or visit Discussions for setup questions. Picking **Send feedback / report a bug** in the tray menu opens the same page without sending anything automatically.
