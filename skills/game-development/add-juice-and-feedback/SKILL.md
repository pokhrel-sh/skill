---
name: add-juice-and-feedback
description: Make actions feel responsive and weighty with layered hit feedback, hitstop, shake, squash, sound and haptics tuned in a deliberate order. Use when combat feels floaty or weak, hits do not register with players, jumping feels dull, a prototype feels lifeless, or so many effects were added that nobody can read the screen. Not for wrong-looking materials and lighting; see fix-game-visual-quality-problems.
license: MIT
metadata:
  subcategory: presentation
  technologies: any, unity, unreal engine, godot
  stage: implement
  level: junior
  environment: any
  tools: frame stepping, screen recording
  outputs: feedback recipes, impact tiers, intensity settings
  related: implement-game-camera-systems, implement-game-audio-with-middleware, build-animation-state-machines, implement-game-accessibility-options, eliminate-game-frame-hitches
  version: '1.0'
  provenance: original
---

# Add juice and feedback

End state: with the HUD hidden and the sound low a player still knows that the hit landed, how hard, and on whom, and the strongest effects are kept for the most important events.

## Fix the action before decorating it

1. **Measure input to first visible change.** Above roughly 100 ms no effect will help. Remove exit times, long wind-ups and queued state changes first.
2. **Check forgiveness**: input buffering, coyote time, and hitboxes a little larger than the sword. "Weak" combat is frequently combat that misses.
3. **Look at the pose.** A readable wind-up and an extreme contact pose carry more weight than particles.

## Workflow

Build one hit completely, adding a layer at a time and playing after each:

| Layer | Starting point |
|---|---|
| Target reaction | Flash for 2 to 4 frames, flinch pose, directional knockback |
| Hitstop | 40 to 60 ms light, 80 to 120 ms heavy; attacker and target only |
| Sound | Transient, body and tail; the lowest frequencies for the heaviest hits |
| Particles | Along the strike direction and gone within 0.3 s |
| Camera | Trauma-based shake or a small kick in the direction of the hit |
| Haptics | Short, sharp pulse in the same frame as the sound |
| Persistence | Decals, debris, bent grass: the world remembers |

Then:

- **Define three to five impact tiers** in data (graze, hit, heavy, kill, boss), and let events choose a tier. Contrast between tiers does more than absolute strength.
- **Animate with curves that overshoot and settle.** Scale changes keep volume: stretching to 1.2 vertically means about 0.91 on the other two axes, since 1.2 × 0.91² ≈ 1.
- **Interrupt cleanly.** Each effect restarts from the current value and always returns to rest.

## Pitfalls

- **Hitstop through the global time scale.** It also freezes projectiles, other players, music-synchronised logic and timers. Pause the two animators and movements instead. In multiplayer this must be local and cosmetic.
- **Tween stacking.** Ten quick hits each start "scale to 1.2" from an already enlarged object, and it grows for good. Store the rest scale once.
- **Shake that hides information.** Full strength at each bullet makes aiming impossible and people sick. Cap the total, and connect it to the comfort slider.
- **All effects on the same frame at the same size** turn into one white blob. Delay debris and tail sounds by 30 to 80 ms.
- **First use hitches.** The first explosion compiles shaders and loads sound exactly at the moment of impact. Warm it up in loading.
- **Flash through material instances created on every hit** leaks materials in Unity and breaks batching. Use a property block or a shader parameter.
- **Identical sound every time** tires within minutes: vary samples, and pitch slightly.
- **Juice on menus used a hundred times.** A 400 ms flourish becomes a delay on the tenth visit; keep it under 150 ms and skippable.

## Verify

- Record at 60 FPS and step through one hit. Contact pose, flash, stop, sound and shake begin on the intended frame.
- A/B it with someone who has not seen the game: same mechanics with and without the layer. Keep it only if they notice something better.
- Mute, then play. Next hide particles, then play. The hit has to survive each loss.
- Fight ten enemies together and ask the tester what killed them. If they do not know, reduce the lower tiers.
- Return after 30 minutes of play; what still pleases at that stage is worth keeping.

## References

- [Juice It or Lose It (GDC Vault)](https://www.gdcvault.com/play/1016487/Juice-It-or-Lose)
- [XAG 118: photosensitivity limits for flashes](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/118)
