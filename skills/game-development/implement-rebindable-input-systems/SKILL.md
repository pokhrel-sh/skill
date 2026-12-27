---
name: implement-rebindable-input-systems
description: Build an input layer of named actions, contexts, dead zones, buffering and player rebinding for keyboard, mouse, gamepad and touch. Use when keys are hard-coded, WASD is wrong on AZERTY keyboards, a rebind is lost after restart, menus and gameplay both react to one press, sticks drift, or prompts show the wrong buttons. Not for desktop-wide hotkeys; see implement-global-shortcuts-and-input-hooks.
license: MIT
metadata:
  subcategory: core-systems
  technologies: any, unity, unreal engine, godot
  stage: implement
  level: mid
  environment: any
  tools: input debugger
  outputs: action map, rebinding screen, saved overrides, device-aware prompts
  related: implement-game-accessibility-options, build-game-hud-and-menus, build-kinematic-character-controllers, implement-fixed-timestep-loops, implement-global-shortcuts-and-input-hooks
  version: '1.0'
  provenance: original
---

# Implement rebindable input systems

End state: gameplay reads actions and never keys, every action can be rebound on every device without locking the player out, and on-screen prompts follow the device in use.

## Workflow

1. **List actions as intentions** (`Jump`, `Interact`, `Move`), with a value type: button, axis or 2D vector. Search the code for raw key reads and route each through an action.
2. **Group them into contexts** with priority: Dialog over Menu over Vehicle over OnFoot. The topmost context that binds a control consumes it. This cures the "closing the menu also fires the gun" bug, together with waiting for release before the lower context accepts that button.
3. **Store physical positions, display labels.** Save the scancode (`KeyboardEvent.code`, Godot `physical_keycode`), which keeps WASD in place on any layout, and ask the OS for the label to show. Use character codes only for mnemonic keys such as "I for inventory".
4. **Shape the sticks**: a radial dead zone with rescaling, then a response curve.

   ```python
   def shape(x, y, inner=0.15, outer=0.95):
       m = (x * x + y * y) ** 0.5
       if m <= inner:
           return 0.0, 0.0
       k = min((m - inner) / (outer - inner), 1.0) / m
       return x * k, y * k
   ```

   Per-axis dead zones make slow diagonals snap to the axes, and skipping the rescale makes speed jump at the edge.
5. **Buffer presses for gameplay.** Hold a jump press for about 100 ms before landing, and accept one shortly after leaving a ledge. Store the time of the press and consume it once.
6. **Build the rebind flow**: listen, ignore pointer movement and stick noise, allow cancel, detect conflicts, apply, save. On conflict offer to swap; refusing without explanation frustrates.
7. **Save only the overrides**, keyed by action ID and device type, so that new default actions reach existing players.
8. **Switch prompts on meaningful input** from another device, with a threshold to stop a drifting stick from flickering them.

## Decisions

| Engine | Starting point | Trap |
|---|---|---|
| Unity Input System | `PerformInteractiveRebinding()`, `SaveBindingOverridesAsJson()` | The action must be disabled during rebinding, and the operation must be disposed or it leaks native memory. Composite parts such as WASD need their own binding index |
| Unreal | Enhanced Input mapping contexts and user settings | Applied contexts live on the PlayerController's input object, so add them again whenever a new controller is created |
| Godot | `InputMap` | Runtime edits are not written to project settings, so save and reapply at startup |

## Pitfalls

- **Multiplying mouse movement by frame time.** A mouse delta already covers the frame, so doing so ties sensitivity to frame rate. Stick look *is* a rate and needs it.
- **Unbindable essentials.** If Confirm or Cancel can be unbound in menus, the player is stuck. Reserve fallbacks and keep "reset to defaults" reachable by every device.
- **Held state after focus loss.** Alt-tab eats the release event and the character runs forever. Clear all states when focus is lost.
- **Controller order.** Indices change when devices reconnect. Bind players to a device ID, and pause when an active pad disconnects.
- **Steam Input presents many pads as Xbox controllers**, so glyphs guessed from the device name can be wrong. Query the platform's glyph API where available.
- **Keyboard ghosting.** Cheap keyboards drop some three-key combinations; offer alternatives for simultaneous actions.

## Verify

- Rebind every action on every device, restart, and complete the tutorial.
- Switch the OS layout to AZERTY and Dvorak: movement stays under the same fingers and labels match the keycaps.
- Unplug the pad mid-game, reconnect it, and connect a second one.
- Play one-handed and without a mouse to expose actions that cannot be remapped.
- Log raw and shaped stick values while rolling the stick slowly around its rim; look for flats, jumps or square corners.

## References

- [Unity Input System bindings and rebinding](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/manual/ActionBindings.html)
- [Godot InputMap](https://docs.godotengine.org/en/stable/classes/class_inputmap.html)
- [KeyboardEvent.code](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/code)
- [W3C Gamepad specification](https://www.w3.org/TR/gamepad/)
