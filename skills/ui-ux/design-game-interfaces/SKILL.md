---
name: design-game-interfaces
description: Design what a game's HUD, menus, maps and inventories show and how they read from a sofa, a handheld or a desk, with text sizes, safe areas, focus navigation and input prompts. Use when playtesters miss health or objectives, when TV text is unreadable, when menus are painful on a gamepad, or before Steam Deck or console review. Not for engine implementation; see build-game-hud-and-menus.
license: MIT
metadata:
  subcategory: contexts
  technologies: any
  stage: design
  level: mid
  environment: console, handheld, pc
  tools: game captures, physical displays
  outputs: information priority table, screen layouts, text size specification, focus map
  related: build-game-hud-and-menus, implement-game-accessibility-options, design-player-onboarding, implement-rebindable-input-systems, establish-visual-hierarchy
  version: '1.0'
  provenance: original
---

# Design game interfaces

End state: players notice urgent information without looking for it, read every word at the real viewing distance, and move through menus without a cursor.

## Workflow

1. **Tabulate information by urgency**, for each game mode:

   | Need | Example | Treatment |
   |---|---|---|
   | React within a second | Low health, incoming hit | Near the centre or on the character, plus sound or vibration |
   | Glance in action | Ammunition, cooldowns | Fixed corner, shape readable in peripheral vision |
   | Check in a lull | Objective, map | Edge; appears on change or on request |
   | Study | Inventory, skills | Separate screen; decide whether time stops |

2. **Try to put it in the world** (weapon counter, limping, posture), but keep a plain HUD option, since such cues fail for players with low vision or hearing loss.
3. **Set text size from the display.** Microsoft's guideline 101 gives minimum defaults of 26 px at 1080p for console and 18 px for PC, doubled at 4K, measured from ascender to descender rather than by font size setting. Steam Deck review requires characters no smaller than 9 px at 1280 by 800.
4. **Lay out inside the safe area.** Android TV guidance uses a 5% margin on each side. Backgrounds may run to the edge, information may not.
5. **Design menus for directional focus**: a clear starting item, a predictable neighbour in each direction, wrap or stop stated, memory of the last position, and a focus style visible from three metres (size or movement, not a faint outline).
6. **Keep one meaning per button** across screens: confirm, back, tabs on shoulder buttons.
7. **Show prompts for the active device** and switch as soon as another is used.
8. **Test contrast over the worst scene**: snow, explosions, dark caves. Use an outline, a shadow or a backing plate.

## Decisions

- **Radial menu** for up to about eight choices made under pressure. **Grid** for browsing. **List** when names matter more than icons.
- **Cursor on a gamepad** only for maps and free placement; add snapping.
- **Pausing or live inventory** is a rules decision. If live, fewer steps and a view of threats are essential.
- **Ultra-wide**: anchor glance items to a central 16:9 region by default, with a slider to move them outwards.

## Pitfalls

- **Reviewing on a monitor at 60 cm.** Stand back until the screen looks as small as a TV does across a room.
- **Scaling by resolution alone.** Handhelds have the same pixel count as old laptops at a fraction of the size. Provide a UI scale, with text to 200% without loss.
- **Colour alone for teams or rarity.** Add shape, a letter or a pattern.
- **Hold-to-confirm on everything** slows menus and hurts players with limited strength. Provide a toggle.
- **Everything flashes at once** in a crisis. Set a limit of one centre-screen message, with a queue by priority.
- **Localised strings**: German overflows buttons, and Japanese needs a larger minimum. Check both early.
- **Damage vignettes that hide the screen** when sight matters most.

## Verify

- Freeze ten random captures from combat. For each, a new player states health, objective and threat within three seconds.
- Measure the smallest text in each capture from the ascender to the descender at native resolution, and compare with step 3.
- Play for 30 minutes on a TV from the sofa and on a handheld at arm's length. List every squint.
- Traverse all menus with the directional pad only: no dead ends, no lost focus after closing a popup.
- Turn off the sound, then view in greyscale. Critical events are still noticed.

## References

- [Xbox Accessibility Guideline 101: Text display](https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/101)
- [Xbox Accessibility Guideline 112: UI navigation](https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/112)
- [Steamworks: Steam Deck compatibility review](https://partner.steamgames.com/doc/steamdeck/compat)
- [Android TV: Layouts and overscan](https://developer.android.com/design/ui/tv/guides/styles/layouts)
