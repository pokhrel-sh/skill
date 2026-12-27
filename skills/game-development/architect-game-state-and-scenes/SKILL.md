---
name: architect-game-state-and-scenes
description: Structure a game's top-level flow (boot, menu, loading, play, pause, results) and scene transitions as an explicit state stack with owned lifetimes. Use when pausing breaks animations or timers, returning to the menu duplicates managers, transitions crash on destroyed objects, or booleans like isPaused and isLoading contradict each other. Not for character animation states; see build-animation-state-machines.
license: MIT
metadata:
  subcategory: core-systems
  technologies: any
  stage: design
  level: mid
  environment: any
  tools: none
  outputs: state stack, transition table, scene loading flow
  related: structure-unreal-gameplay-framework, structure-godot-scenes-and-signals, implement-fixed-timestep-loops, build-versioned-save-systems, eliminate-game-frame-hitches
  version: '1.0'
  provenance: original
---

# Architect game state and scenes

End state: one object owns the application flow, exactly one place requests a transition, and every state cleans up everything it created.

## Discover

- Search for flags such as `isPaused`, `inMenu`, `gameOver` and `loading`. Write out which combinations are legal; the illegal ones are your current bugs.
- List objects that survive a scene change and who creates them.
- Note every direct call to load a scene from gameplay code.

## Workflow

1. **Draw the transition table first**: current state, event, next state. Any cell nobody can answer ("inventory open when the host disconnects?") is a design gap to settle now.
2. **Use a stack, not a flat machine.** Pause, inventory and dialogs push over Play; results replace it. Each entry declares three properties:

   | State | Updates below | Renders below | Takes input |
   |---|---|---|---|
   | Pause | no | yes | exclusively |
   | Inventory in a real-time game | yes | yes | exclusively |
   | Toast or achievement | yes | yes | no |

3. **Queue transitions and apply them at one point**, at the end of the frame. Applying them inside a collision callback destroys objects that the engine is still iterating over.
4. **Give each state a scope** that records everything it creates: entities, subscriptions, timers, loaded assets. `exit()` disposes the scope and needs no knowledge of its contents.
5. **Boot from a tiny persistent scene** that creates services once, then loads the menu additively. Never go back to the boot scene.
6. **Pass data explicitly.** `enter(LevelRequest { levelId, seed, loadout })` replaces globals set just before a load, and gives tests and debug menus an entry point to any situation.
7. **Load behind a state**, not a coroutine: begin async load, wait for assets, initialise, warm up, then fade in. Include failure and cancellation exits.

## Pitfalls

- **Global time scale as pause.** Setting it to zero also stops UI animation, tweens and delayed calls, while code on unscaled time continues. Give gameplay and UI separate clocks.
- **Duplicate managers.** A persistent object placed in an ordinary scene is created again on each visit. The bootstrap scene removes the cause; "destroy myself if one exists" leaves one frame in which both have run.
- **Unity's `allowSceneActivation = false`** halts progress at 0.9, and holds back every other queued async operation until you release it. Loading a second scene in parallel then appears to hang.
- **Callbacks after exit.** A web request or tween finishes and touches a dead level. Tie it to the scope's cancellation token.
- **Fading before the first real frame.** Shaders compile and physics settles during the first frames; hold the cover for several rendered ones.
- **Suspending the app is not pausing the game.** On mobile and consoles the OS may never resume you, so save on suspend.
- **Overlapping transitions** from a double click. Ignore or queue requests while one is running, and log which was discarded.

## Verify

- Automate menu, play, pause, quit, menu for 50 cycles. Object count, subscriptions and memory return to baseline.
- Fuzz the state machine: send random events every frame for ten minutes with assertions that a single state holds input and no illegal pair is active.
- Interrupt each transition (alt-tab, controller unplugged, network loss) and confirm where the player lands.
- Start directly in any level from the command line without visiting the menu.
- Record transitions on the slowest device, and step through them for flashes of unlit, empty or half-loaded frames.

## References

- [Game Programming Patterns: State](https://www.gameprogrammingpatterns.com/state.html)
- [Unity AsyncOperation.allowSceneActivation](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/AsyncOperation-allowSceneActivation.html)
- [Godot: pausing games and process mode](https://docs.godotengine.org/en/stable/tutorials/scripting/pausing_games.html)
