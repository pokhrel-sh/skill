---
name: design-player-onboarding
description: Teach a game's controls and ideas through play in the first minutes, and find where new players get lost or leave. Use when testers skip the tutorial and then do not know the controls, many players quit before level two, popups pile up, veterans complain about an unskippable intro, or returning players have forgotten everything. Not for product signup and activation flows; see design-onboarding-flows.
license: MIT
metadata:
  subcategory: production
  technologies: any
  stage: design
  level: mid
  environment: any
  tools: playtest recording, funnel analytics
  outputs: teaching sequence, hint rules, first-session funnel, playtest notes
  related: design-onboarding-flows, run-lightweight-usability-tests, build-game-hud-and-menus, implement-game-accessibility-options, balance-games-with-simulation-and-telemetry
  version: '1.0'
  provenance: original
---

# Design player onboarding

End state: a first-time player does something enjoyable within the first minute or so, uses each core action without being told twice, and nobody who already knows is held up.

## Workflow

1. **List everything the player must know by the end of hour one**, then mark each as *needed now*, *needed later* or *can be discovered*. Teach only the first group early. Three or four mechanics in the first session is plenty for most genres.
2. **Order by dependency and introduce one at a time**, using the same four beats:
   - *Safe*: a place where the action is the only way forward and failure costs nothing.
   - *Test*: the same action with light pressure.
   - *Twist*: combined with something already known.
   - *Rest*: a moment before the next idea.
3. **Let the level ask the question.** A low gap that needs a slide teaches better than "Press B to slide". Show the prompt only when the player has hesitated, say after 4 to 6 seconds in front of it.
4. **Show, then confirm.** Prompts disappear after the action has been performed successfully two or three times, not after a timer.
5. **Never take away control to explain** unless the subject truly requires attention. A camera pan of two seconds beats a dialogue box.
6. **Track knowledge per mechanic**: seen, used, used well. Hints, loading tips and enemy introductions read this record.
7. **Handle the experienced**: skip on the first screen, faster if they show competence, and a practice area reachable from the pause menu.
8. **Handle the returning**: after two weeks away, offer a recap of controls and goal.

## Measure the first session

- Send an event for every beat: started, first success, failures, time taken. Plot the share remaining step by step; a drop larger than its neighbours marks the place.
- Combine with input data. Rapid presses of every button means "I don't know the control"; standing still means "I don't know the goal".
- On Steam, refunds are normally granted for under two hours of play within 14 days of purchase. A slow start is therefore a direct commercial risk.

## Pitfalls

- **Text that must be read while under threat.** Attention goes to the threat, always.
- **Teaching a control at a time when it is not needed.** It is forgotten by the time it matters, and testers then say "it never told me".
- **Tutorial written last by the people who know the game best.** Prototype it as soon as the core actions are stable, and rebuild it near the end.
- **Prompts that name the wrong device** or ignore the player's remapping.
- **Forced success.** If the first enemy cannot win, nothing was learnt about blocking.
- **Front-loaded story, logos and settings** in place of play. Defer everything except language, subtitles and accessibility.
- **Coaching during a test.** The moment you explain, that session ends as evidence.

## Verify

- Watch five people who have never seen the game, silently, with screen and hands recorded. Repeat after each revision using *new* people, since a tester is only new once.
- Afterwards ask each to explain the goal and the controls. List whatever fewer than four of the five can state.
- Play with sound off, and again with all text hidden. Both should remain passable.
- A veteran reaches real gameplay in under two minutes using the skip.
- After release the step-by-step funnel is compared with the one from the test sessions.

## References

- [Game accessibility guidelines: full list](https://gameaccessibilityguidelines.com/full-list/)
- [Steam refund policy](https://store.steampowered.com/steam_refunds/)
- [Steam Playtest](https://partner.steamgames.com/doc/features/playtest)
