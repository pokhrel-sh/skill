---
name: reduce-game-network-bandwidth
description: Cut a game's per-client traffic with relevancy, priority budgets, quantisation and acknowledged deltas, starting from a capture. Use when server egress costs grow with players, clients on weak links stutter in crowds, snapshots exceed the MTU and fragment, or every property is sent as full floats each tick. Not for choosing the authority model; see implement-client-prediction-and-reconciliation.
license: MIT
metadata:
  subcategory: multiplayer
  technologies: any
  stage: optimize
  level: senior
  environment: dedicated game server
  tools: wireshark, engine network profiler
  outputs: bandwidth breakdown, packet format, per-client budget
  related: replicate-unreal-actors, build-unity-netcode-multiplayer, implement-client-prediction-and-reconciliation, choose-lossless-compression, evolve-protobuf-schemas-safely
  version: '1.0'
  provenance: original
---

# Reduce game network bandwidth

End state: every client stays under a stated budget in the busiest scene, no update needs IP fragmentation, and motion looks no worse than before.

## Workflow

1. **Break down one capture from the worst fight** by message type and entity class: bytes per second, updates per second, bits per update. Usually two or three classes make up most of it.
2. **Count the overhead first.** IPv4 and UDP headers take 28 bytes per packet, which at 60 packets per second is 13.4 kbit/s before any content. Merge small messages into one packet per tick.
3. **Send fewer entities.** Relevancy by distance, line of sight, team or room removes whole objects, and nothing else saves as much. Add hysteresis so that entities at the edge do not spawn and despawn repeatedly, because spawns are the largest messages.
4. **Send them less often.** Give each client a byte budget per tick, and fill it from a priority accumulator:

   ```text
   for each relevant entity: accumulator[e] += priority(e)   # distance, in view, attacking
   sort by accumulator, descending
   write until the budget is used; reset the accumulator of those written
   ```

   Nothing starves, and overload lowers update rate gracefully rather than dropping packets.
5. **Quantise by what can be seen:**

   | Field | Encoding | Bits |
   |---|---|---|
   | Position in a 512 m range at about 2 mm | 18 bits per axis | 54 |
   | Rotation | Smallest three: 2-bit index, 3 × 9 bits | 29 |
   | Yaw only | 10 bits, about 0.35° | 10 |
   | Health 0-100 | 7 bits | 7 |

6. **Delta against an acknowledged baseline.** Encode against the last snapshot *this client* confirmed, and include that snapshot's ID. One bit per unchanged entity is then enough.
7. **Keep the payload below about 1,200 bytes** and fragment in your own code when a snapshot must be larger.

## Pitfalls

- **Delta against the previous packet sent.** One loss corrupts everything until a full refresh. Only acknowledged baselines are safe over UDP.
- **Simulating with full precision while sending rounded values.** Client extrapolation starts from a slightly different state and pops at each update. Quantise the authoritative state too, at the tick boundary.
- **General compression on tiny packets.** Generic LZ gains almost nothing at 200 bytes and may enlarge them. Bit packing first; then a trained dictionary or range coder.
- **Compressing secrets alongside player-controlled text** can leak through packet size. Keep authentication tokens out of compressed game packets.
- **Reliable channel for frequent state.** Resending stale positions uses bandwidth exactly when the link is congested.
- **Halving the tick rate as the fix.** It doubles interpolation delay and hurts hit registration. Lower the rate per entity by priority instead.
- **Dormant objects that are not dormant.** A door's jittering float, rewritten each tick, counts as a change. Compare after quantisation.

## Verify

- Replay the same recorded fight before and after. Compare average, 95th percentile and the peak second per client.
- Set the simulator to the minimum supported link (say 256 kbit/s, 100 ms, 3% loss) and play the busiest scene.
- Look at slow rotations, distant aiming and vehicles on a big screen: quantisation shows up as stepping there first.
- Round-trip fuzz the packer with extreme values, and check that both ends reject out-of-range input.
- Confirm in Wireshark that no IP fragments are sent.

## References

- [Snapshot compression](https://gafferongames.com/post/snapshot_compression/)
- [State synchronization and priority accumulators](https://gafferongames.com/post/state_synchronization/)
- [Source multiplayer networking](https://developer.valvesoftware.com/wiki/Source_Multiplayer_Networking)
