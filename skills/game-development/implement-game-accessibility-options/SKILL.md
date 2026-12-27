---
name: implement-game-accessibility-options
description: Add accessibility settings that let more people finish the game, covering remapping, hold and mash alternatives, subtitles, text size, colour, motion, flashing and assists. Use when players report motion sickness, colour-coded puzzles they cannot solve, subtitles too small, quick-time events they cannot do, or a publisher asks for Xbox Accessibility Guidelines coverage. Not for web or app conformance; see audit-wcag-2-2-conformance.
license: MIT
metadata:
  subcategory: presentation
  technologies: any, unity, unreal engine, godot
  stage: implement
  level: mid
  environment: any
  tools: colour vision simulator, flash analysis tool
  outputs: accessibility settings, defaults, playtest findings, feature disclosure
  related: implement-rebindable-input-systems, build-game-hud-and-menus, implement-game-camera-systems, add-juice-and-feedback, audit-wcag-2-2-conformance
  version: '1.0'
  provenance: original
---

# Implement game accessibility options

End state: someone who cannot hold a button, hear dialogue, separate red from green or tolerate camera shake can still complete the game, and can set that up before the first cutscene.

## Workflow

Do these first, because they help the most people for the least effort, and some cannot be added late:

1. **Remap everything**, including menus, sticks and triggers, with sensitivity and inversion per axis.
2. **Replace endurance and timing**: hold ↔ toggle for aim, sprint and crouch; mash → hold; quick-time events that can be skipped or automatic.
3. **Subtitles**: size, background opacity, speaker name, and captions for sounds that carry information. On by default, or offered before the first line is spoken.
4. **Text size.** Xbox guidance asks for at least 26 px at 1080p on console and 18 px on PC, scalable to 200%. Layouts must be built for that from the beginning.
5. **Motion**: separate sliders for screen shake, head bob, motion blur, camera sway and field of view, each reaching zero.
6. **Information by more than colour**: shape, icon, pattern, position or label.
7. **Difficulty in components**: damage taken, enemy speed, puzzle hints, aim assist, chase speed, rather than one "easy" switch.

## Implementation notes

- **Colour.** A full-screen filter does not fix a red-green puzzle and recolours all art. Let players choose the colours of enemy outlines, reticle and team markers from presets, and add a second cue. View the game through deuteranopia and protanopia simulation, then in greyscale; greyscale catches most failures.
- **Flashing.** Avoid more than three flashes per second covering a sizeable part of the screen, and take special care with saturated red. Explosions, lightning and damage flashes stack, so test captured gameplay rather than each effect alone.
- **Audio.** Independent volumes for dialogue, music, effects and cues; a mono option for people who hear with one ear; visual indicators for off-screen threats.
- **Screen narration** needs text and roles for every focusable control, spoken on focus change and interruptible. Start with menus and settings: they are the gate to everything else.
- **Store settings per profile**, apply them before the first frame of content, and read platform preferences where the system exposes them.
- **Never disable achievements** or mock the player for using assists.

## Legal note

In the United States the CVAA covers *communication* features such as voice and text chat, including in games, and requires them to be accessible. Other jurisdictions have their own rules for stores and communication services. Have a specialist confirm the scope for your markets.

## Pitfalls

- **Options three menus deep** that cannot be reached without the ability they provide. Show the essential ones at first launch.
- **Toggle sprint that cancels** at each stop, forcing the press again. Ask toggle users to test it.
- **Subtitles timed to audio only**; long lines vanish too soon. Break into two lines of around 40 characters.
- **Shake switched off in the camera but not in the UI, weapon or cinematics.** Route all of it through one multiplier.
- **Claiming support in the store without testing**, which leads to refunds and lost trust.

## Verify

- Complete the first hour with each configuration in turn: one hand, no sound, greyscale, 200% text, all motion off.
- Run captured footage of the most intense scenes through a photosensitivity analysis tool.
- Pay disabled players to test, early and again before release. Internal simulation finds missing features, but not unusable ones.
- Check that every option survives restart, a new save and cloud sync to another device.

## References

- [Xbox Accessibility Guidelines](https://learn.microsoft.com/en-us/xbox/accessibility/guidelines)
- [XAG 101: text display](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/101)
- [XAG 118: photosensitivity](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/118)
- [Game accessibility guidelines: full list](https://gameaccessibilityguidelines.com/full-list/)
