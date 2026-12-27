---
name: implement-client-prediction-and-reconciliation
description: Make a server-authoritative game respond instantly by predicting the local player, replaying unacknowledged inputs on correction and interpolating everyone else. Use when movement feels delayed by ping, players rubber-band or snap back, corrections happen on every packet, or moving the authority to the server made controls sluggish. Not for hit registration on other players; see implement-lag-compensation.
license: MIT
metadata:
  subcategory: multiplayer
  technologies: any
  stage: implement
  level: senior
  environment: game client and dedicated server
  tools: network condition simulator
  outputs: prediction and replay loop, interpolation buffer, correction metrics
  related: implement-lag-compensation, implement-fixed-timestep-loops, build-kinematic-character-controllers, build-rollback-netcode, reduce-game-network-bandwidth
  version: '1.0'
  provenance: original
---

# Implement client prediction and reconciliation

End state: local input shows on the next frame at any ping, the server alone decides the outcome, and at 150 ms with 2% loss an undisturbed player sees no corrections at all.

## Workflow

1. **Put movement in one pure function** `step(state, input, dt)`, compiled into both client and server, run at the same fixed tick. Everything it reads belongs in `state`: velocity, grounded flag, coyote timer, dash cooldown, the platform being ridden. A field missing here is the usual cause of constant small corrections.
2. **Number inputs by tick.** The client applies input *n* immediately, stores input and resulting state, and sends the last several inputs in every unreliable packet, so one lost packet costs nothing.
3. **Run the client ahead** by half the round trip plus a small margin, so that inputs reach the server just before their tick. Let the server report how early they arrive, and speed the client clock up or down by 1 to 2% rather than jumping.
4. **Acknowledge** with the tick of the last processed input and the authoritative state at that tick.
5. **Compare, then replay:**

   ```text
   on snapshot(ack_tick, server_state):
       discard history older than ack_tick
       if distance(history[ack_tick].state, server_state) < EPSILON: return
       state = server_state
       for t in ack_tick+1 .. current_tick:
           state = step(state, history[t].input, DT)
           history[t].state = state
   ```

6. **Hide the error visually.** Add the difference between the old and new rendered positions as an offset that decays over about 100 ms. The simulation moves at once and only the mesh lags. Beyond a couple of metres, snap.
7. **Interpolate remote entities** between two received snapshots, rendered two to three send intervals in the past. Do not predict other players' movement by default: they change direction faster than your guess survives.

## Decisions

- **What to predict:** own movement, animation, muzzle flash, ammo count. **Never** kills, pickups that others can contest, or currency, because taking them back is worse than the wait.
- **Correct on state or resend input?** Always the server's state. Never let the client send its position "within tolerance": that is a speed hack with a limit.
- **Predicted spawns** (a rocket) need a client-made key echoed by the server so the two can be matched. Otherwise players see two rockets.

## Pitfalls

- **Comparing the server state with the *current* client state.** They are a round trip apart, so every packet "mispredicts". Compare at the acknowledged tick.
- **Side effects during replay.** Footsteps, particles and damage fire again for each replayed tick. Pass an `is_replay` flag and emit effects only on the first run.
- **Replay cost.** At 60 Hz and 200 ms the client reruns 12 or more ticks in one frame. Collision queries dominate; budget for the worst supported ping.
- **Physics-engine bodies** cannot usually be resimulated alone. Predict with a kinematic controller, and let other bodies be interpolated.
- **Epsilon too tight for quantised state.** Round the client's stored state the same way as the packet, or the two never match.
- **Player pushes player.** Both sides predict against a delayed version of the other. Use soft separation, or make teammates non-solid.

## Verify

- Log corrections per minute with magnitude and cause. Walking in empty space at 150 ms and 2% loss gives zero.
- Inject faults: drop 20 consecutive packets, teleport on the server, apply a server-side knockback. Each recovers in under a second without oscillation.
- Record the screen at high frame rate and count frames from key press to motion; the count does not change between 0 and 200 ms ping.
- Watch a second client at the same time. Remote movement must look even, not only the local player's.

## References

- [Client-side prediction and server reconciliation](https://www.gabrielgambetta.com/client-side-prediction-server-reconciliation.html)
- [Source multiplayer networking](https://developer.valvesoftware.com/wiki/Source_Multiplayer_Networking)
- [Overwatch gameplay architecture and netcode](https://www.gdcvault.com/play/1024001/-Overwatch-Gameplay-Architecture-and)
