---
name: implement-fixed-timestep-loops
description: Implement a game loop that simulates at a fixed rate, renders at any rate with interpolation, and never spirals under load. Use when jump height or speed changes with frame rate, movement jitters on 144 Hz monitors, a long hitch makes physics explode, or input presses are missed or doubled between physics steps. Not for tuning the solver itself; see stabilize-game-physics.
license: MIT
metadata:
  subcategory: core-systems
  technologies: any
  stage: implement
  level: mid
  environment: any
  tools: none
  outputs: loop implementation, interpolation layer, frame-rate independence tests
  related: stabilize-game-physics, build-deterministic-lockstep, implement-game-camera-systems, build-kinematic-character-controllers, implement-client-prediction-and-reconciliation
  version: '1.0'
  provenance: original
---

# Implement fixed timestep loops

End state: the same inputs give the same simulation at 30, 60, 144 and uncapped FPS, motion looks smooth at each, and a two-second stall slows the game instead of breaking it.

## Workflow

1. **Accumulate real time and consume it in fixed steps:**

   ```cpp
   const int64_t STEP_NS = 1'000'000'000 / 60;
   const int64_t MAX_FRAME_NS = 8 * STEP_NS;      // drop time instead of spiralling

   int64_t now = clock_ns();                       // monotonic
   accumulator += std::min(now - previous, MAX_FRAME_NS);
   previous = now;

   while (accumulator >= STEP_NS) {
       prev_state = curr_state;
       input.latch_for_tick();
       simulate(curr_state, input, STEP_NS);
       accumulator -= STEP_NS;
       ++tick;
   }
   float alpha = float(accumulator) / float(STEP_NS);
   render(interpolate(prev_state, curr_state, alpha));
   ```

2. **Keep time as integers** (nanoseconds or tick counts). A `float` of seconds loses millisecond resolution after a few hours, and motion slowly turns jerky.
3. **Interpolate rendering only.** Lerp positions, slerp rotations, and never write the blended value back to the simulation.
4. **Latch input per tick.** Poll once per frame, OR button edges into a pending set, and clear it after the first tick that consumes it. Clearing per frame loses presses at high FPS, when many frames run no tick; not clearing between ticks doubles them at low FPS.
5. **Mark teleports** so interpolation skips them, otherwise a respawning object smears across the level for one frame.
6. **Express all game time in ticks**: cooldowns, animation events and timers that affect gameplay.

## Decisions

| Tick rate | Suits |
|---|---|
| 20-30 Hz | Strategy, large player counts; needs interpolation |
| 60 Hz | Default for action |
| 120 Hz or more | Fighting, racing, fast small projectiles, stiff physics |

- **Interpolation or extrapolation?** Interpolation shows the state up to one tick late (16.7 ms at 60 Hz) and is always correct. Extrapolation removes that delay but overshoots at walls and must snap back. Start with interpolation, and render the local camera's rotation directly from input.
- **Engine loops**: Unity steps at 0.02 s with a separate maximum allowed timestep; Godot steps at 60 Hz and caps at 8 steps per frame. Use these rather than nesting your own accumulator inside them.

## Pitfalls

- **Beat patterns at "equal" rates.** A 59.94 Hz display with a 60 Hz tick occasionally runs zero or two steps, seen as a stutter every several seconds. Snap measured deltas within about 0.2 ms of a common refresh interval to that interval.
- **Damping written as `v *= 0.98`** hides a dependence on step length. It is safe within a fixed tick, but breaks when someone changes the tick rate; use `v *= exp(-k * dt)`.
- **Mixed clocks.** Audio, video and network time drift from the loop clock. Slave gameplay to ticks and correct presentation gradually.
- **Moving objects in the render callback** while others move in ticks makes them shake relative to one another.
- **Clamping hides overload.** Count dropped nanoseconds and show them in the debug overlay, or slow motion on weak devices goes unreported.
- **Simulation cost close to the step length** never recovers after a hitch. Keep a tick under half of the step on the lowest target.

## Verify

- Replay a recorded input stream at 30, 60, 144 and uncapped FPS. The state hash at tick 3,600 is identical.
- Sleep for two seconds in mid-frame: at most the capped number of steps run, and nothing falls through the floor.
- Film or step through a constant-speed object at 144 Hz with a 30 Hz tick; frame-to-frame displacement is even.
- Tap a button for less than one tick and hold it across several; each gives exactly one press.

## References

- [Fix Your Timestep!](https://gafferongames.com/post/fix_your_timestep/)
- [Game Programming Patterns: Game Loop](https://www.gameprogrammingpatterns.com/game-loop.html)
- [Godot physics interpolation](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/index.html)
