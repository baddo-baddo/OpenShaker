# Presets and strengths

[OpenShaker guide](README.md) › Using OpenShaker

How each game gets its own preset, how strengths and switches are saved, and how to go back to the calibrated levels.

## One preset per game

A **preset** contains your settings for one game: the strength of each effect and its on/off setting. The **Preset** list has nine entries:

- Forza Motorsport
- Forza Horizon 5
- Forza Horizon 6
- Assetto Corsa EVO
- Assetto Corsa Competizione
- Assetto Corsa
- BeamNG.drive
- Trackmania
- Other games (untuned)

Forza Horizon 5 and 6 use the same calibration, but they have **different presets**. Thus, a change that you make for one game does not change the other game. This also applies to the three Assetto Corsa games, which use the Assetto Corsa EVO calibration.

**Other games (untuned)** is for a game that has no preset. It uses the Forza Motorsport calibration, which we did not tune for other games. No game that OpenShaker reads at this time uses it.

In the Forza games, the Assetto Corsa games and BeamNG.drive, most effects use [Direct oscillator effects](Effects-Overview.md#direct-oscillator-effects) by default. Their strengths and on/off boxes are part of the preset, as for all effects, though a small slider movement makes a larger change.

**The detected game decides what plays.** When a game starts sending telemetry, its preset becomes active, the window jumps to it, and the message line says "*&lt;preset&gt;* preset is active." If the name of the game is different from the name of the preset, the message also shows the game in brackets.

The note next to the list tells you what editing will do:

| Note | Meaning |
|---|---|
| (active, editing changes what you feel now) | You edit the preset that plays. |
| (loaded, editing changes what you feel now) | The haptics are off. OpenShaker will use this preset. |
| (editing; *&lt;preset&gt;* is active) | You are looking at a different preset from the one playing. Changes are saved but you won't feel them until that game is detected. |

Good to know:
- **While the haptics are running**, picking a preset only opens it for editing. **While they are stopped**, picking a preset makes it the active one.
- Turning the mouse wheel over the list also changes the preset.
- If a game is detected while you are typing a strength, the window switches preset, your unfinished number is dropped, and the message adds "The number you were typing was not applied."
- On a brand-new install nothing has been detected yet, so **Forza Motorsport** is used.
- Horizon 5 and 6 share one profile file, so after a restart the window opens on **Forza Horizon 5** until Horizon 6 is detected again.

## Saving

- Strengths and Master save themselves about 0.8 s after you stop changing them. The device, Advanced
  settings and the Haptics on switch save immediately, and Quit also saves.
- A tick box is only saved when it differs from the preset's own setting, so a later calibration update
  still reaches you.
- You edit the preset **shown in the picker**. If that is not the game playing right now, you feel the
  change only once that game is detected.

## Going back to the calibrated levels

**Reset preset to calibrated**, at the bottom of the window, puts every effect of the preset **on screen**
back to 100 % and to the preset's own on/off setting. The message reads "*&lt;preset&gt;*: back to 100% (the
calibrated level)." Master and your other presets are not changed.

## Strengths and Master

Each preset keeps a strength from 0 to 200 % for every effect; **Master** (0-100 %) is one level for all presets. What a strength does to the sound is explained in [What the strength slider does](Effects-Overview.md#what-the-strength-slider-does).

---

**Next:** [Advanced settings](Advanced-Settings.md)

**See also:** [The Effects rows](The-Main-Window.md#effects) · [Effects overview](Effects-Overview.md)
