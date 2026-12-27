---
name: build-rollback-netcode
description: Build peer-to-peer rollback netcode that predicts remote inputs, restores saved states and resimulates within one frame. Use when a fighting, platform-fighter or sports game feels delayed online, delay-based netcode stutters with ping spikes, GGPO integration desyncs, one-sided rollbacks appear, or resimulation makes the frame rate drop. Not for large unit counts; see build-deterministic-lockstep.
license: MIT
metadata:
  subcategory: multiplayer
  technologies: ggpo, cpp, any
  stage: implement
  level: staff
  environment: native game client
  tools: network condition simulator, state hashing
  outputs: save and load functions, rollback loop, sync test, desync reports
  related: build-deterministic-lockstep, implement-fixed-timestep-loops, implement-client-prediction-and-reconciliation, design-entity-component-systems, test-time-and-randomness-deterministically
  version: '1.0'
  provenance: original
---

# Build rollback netcode

End state: local input keeps a small fixed delay at any reasonable ping, late remote inputs correct the past invisibly, and two peers never disagree about a frame whose inputs are confirmed.

## Before you start

Rollback has three requirements, and lacking any of them ends the project: a deterministic tick, a complete state that can be saved and restored in well under a millisecond, and a tick cheap enough to run many times per frame. Measure the third now:

```text
resim_budget  = 16.7 ms - render - one normal tick
max_rollback  = resim_budget / (tick_cost + save_cost)     want >= 8 frames
```

Retrofitting an engine whose animation, physics and scripts own their state is usually harder than rewriting the gameplay layer.

## Workflow

1. **Separate simulation from presentation.** The simulation is a function of previous state and both players' inputs. It holds positions in fixed-point or strictly controlled floats, the RNG state, timers, hitstop counters and animation *frame numbers*.
2. **Keep state in one flat block** with indices in place of pointers, so save and load are a `memcpy`. Allocate nothing in a tick.
3. **Add input delay of 1 to 3 frames** and cover the rest by rollback. GGPO's guide advises as much delay as you can add without harming the feel.
4. **Predict remote input by repeating the last one.** At 60 Hz most frames equal the previous frame, so this is right far more often than it sounds.
5. **On a mismatch**, load the last confirmed frame, resimulate to the present with corrected inputs and save again on the way.
6. **Stall at the limit.** When the remote is more than about 8 frames behind, pause rather than predict further.
7. **Balance time between peers.** The machine that runs ahead does all the rolling back. Exchange frame advantage and have the leader wait a frame now and then until both sides see similar rollback counts.
8. **Reconcile effects afterwards.** Give each sound and particle an ID of (frame, type, owner). After resimulation, keep those that still exist, fade out those that do not and start those that are new, without restarting a sound already playing.

## Pitfalls

- **Skipping the sync test.** GGPO's sync test session rolls back every frame offline and compares checksums. Run it from the first week; almost every desync appears there with no network involved.
- **Uninitialised padding in the hashed struct.** Checksums differ while the state is identical. Zero the block at creation, or hash fields one by one.
- **Loading a state that leaves caches stale**: broadphase trees, animation poses, "already played" flags. Anything derived must be rebuilt or be part of the state.
- **Fast startup moves teleport in.** With 5 frames of rollback a remote attack appears on its sixth frame. This is a design matter: give moves enough startup, or the best netcode still feels unfair.
- **Hitstop and super freezes** implemented by pausing the engine clock are not part of the state. Count them in frames.
- **Sending only the latest input.** Send every unacknowledged one; at a few bits per frame the packet stays tiny.

## Verify

- Sync test passes for one hour of random inputs with a maximum rollback of 8 frames.
- Exchange a hash of each confirmed frame during matches; on mismatch dump both states and the input log, then compare field by field.
- Play at 60, 120 and 180 ms with 5% loss and 30 ms jitter. Average rollback stays similar on both sides.
- Film a match at 120 ms and step through hits: no flickering sparks, doubled voices or sliding characters.
- Worst-case frame with full resimulation stays within budget on minimum hardware.

## References

- [GGPO developer guide](https://github.com/pond3r/ggpo/blob/master/doc/DeveloperGuide.md)
- [Box2D: determinism](https://box2d.org/posts/2024/08/determinism/)
- [Jolt Physics: deterministic simulation and rollback](https://jrouwe.github.io/JoltPhysics/index.html)
