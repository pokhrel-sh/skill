---
name: build-game-hud-and-menus
description: Implement HUD and menus in an engine so they scale to any screen, work fully by controller, and cost almost nothing when idle. Use when UI is tiny on a TV or Steam Deck, gamepad focus disappears, a health bar change rebuilds the whole canvas, menus freeze while paused, or text is cut off at ultrawide. Not for deciding what to show and visual style; see design-game-interfaces.
license: MIT
metadata:
  subcategory: presentation
  technologies: unity, unreal engine, godot
  stage: implement
  level: mid
  environment: any
  tools: ui profiler, device resolution presets
  outputs: UI layer, focus navigation, scaling setup, resolution captures
  related: design-game-interfaces, implement-rebindable-input-systems, implement-game-accessibility-options, localize-games, architect-game-state-and-scenes
  version: '1.0'
  provenance: original
---

# Build game HUD and menus

End state: every screen can be completed with a controller alone, looks right from 1280×800 to 4K ultrawide, updates only when its data changes, and never swallows or leaks gameplay input.

## Workflow

1. **Bind to state through events.** The HUD subscribes to "health changed" and reads the current value when it opens. Widgets never own game data and gameplay never knows widgets exist.
2. **Run screens as a stack.** Push pause, settings and confirmation; back pops one level. The top screen owns input, and the stack restores the focused element beneath when it closes.
3. **Set scaling by reference resolution:**

   | Engine | Setting |
   |---|---|
   | Unity uGUI | Canvas Scaler, *Scale With Screen Size*, with *Expand* or a match value chosen for your aspect range |
   | Unreal UMG | DPI curve in the User Interface project settings, evaluated on the shortest side |
   | Godot | Stretch mode `canvas_items`, aspect `expand`; use *integer* scale mode for pixel art |

   Anchor HUD groups to corners, and cap their spread on 32:9 so eyes need not travel.
4. **Apply the safe area** for notches (Unity `Screen.safeArea`) and televisions, and offer a HUD margin slider.
5. **Make focus explicit.** Focus an element on every open, remember the last one per screen, define neighbours where automatic navigation crosses columns, and move focus *before* disabling or destroying the focused item.
6. **Follow the last used device.** Switch glyphs and show or hide the cursor on real input only; ignore stick noise and one-pixel mouse movement.
7. **Animate on unscaled time**, so that a pause menu works with the game clock at zero.

## Performance

- **uGUI**: one changed element dirties its entire Canvas. Put timers, bars and markers on a separate Canvas from static frames, turn off *Raycast Target* on decoration, and avoid nested layout groups on anything that changes.
- **UMG**: a property binding is evaluated every frame. Replace with event-driven setters, and wrap static areas in an Invalidation Box.
- Hide a uGUI screen by disabling the Canvas component; deactivating the object throws away its buffers and rebuilds on return.
- Update numbers only when the *displayed* string would differ. A timer in tenths does not need 60 text rebuilds per second.
- When an opaque full-screen menu is open, stop rendering the world behind it.

## Pitfalls

- **The confirming press also fires in the game.** The button that closes a menu makes the character jump. Swallow it until released.
- **Lists that scroll without following focus**, so the selected row is off-screen. Scroll to it on focus change.
- **World-space markers divided by a negative depth** appear mirrored on the opposite side when the target is behind the camera. Test depth, then clamp to the edge.
- **Damage numbers and markers allocated for each hit.** Pool them.
- **Mouse-only patterns**: tooltips on hover, drag and drop, sliders without step input. Provide a pad equivalent for each.

## Verify

- Unplug mouse and keyboard and complete a full session: new game, settings, inventory, save, quit.
- Capture every screen at 1280×800, 1920×1080, 2560×1080, 3840×2160 and a notched phone, and *look at them all*. Lowest text height at 1280×800 is 9 px for Steam Deck Verified, and 12 or more reads better.
- Profile a still scene. UI cost is close to zero with no layout or rebuild work.
- View from three metres on a television.

## References

- [Unity Canvas Scaler](https://docs.unity3d.com/Packages/com.unity.ugui@2.0/manual/script-CanvasScaler.html)
- [Unity UI optimisation tips](https://unity.com/how-to/unity-ui-optimization-tips)
- [Godot multiple resolutions](https://docs.godotengine.org/en/stable/tutorials/rendering/multiple_resolutions.html)
- [Steam Deck compatibility criteria](https://partner.steamgames.com/doc/steamhardware/compat)
