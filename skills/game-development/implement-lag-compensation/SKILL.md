---
name: implement-lag-compensation
description: Rewind hitboxes on the server to what the shooter saw, so well-aimed shots register fairly without letting high-ping players abuse it. Use when players must lead targets by their ping, shots that clearly hit do nothing, victims die after reaching cover, or the server trusts client hit reports. Not for smoothing your own movement; see implement-client-prediction-and-reconciliation.
license: MIT
metadata:
  subcategory: multiplayer
  technologies: any
  stage: implement
  level: senior
  environment: dedicated game server
  tools: network condition simulator, hitbox debug drawing
  outputs: hitbox history, rewind query, fairness limits
  related: implement-client-prediction-and-reconciliation, replicate-unreal-actors, build-unity-netcode-multiplayer, reduce-game-network-bandwidth, build-animation-state-machines
  version: '1.0'
  provenance: original
---

# Implement lag compensation

End state: a shot is judged against the poses the shooter's screen was showing, within a published limit, and every claim from the client can be checked.

## Workflow

1. **Record history on the server.** After each tick store the transform of every hitbox (or the animation inputs needed to rebuild it), root position and stance, in a ring buffer covering the maximum rewind.
2. **Reconstruct the shooter's view time:**

   ```text
   view_time = server_time_when_command_arrived
             - one_way_latency
             - interpolation_delay_of_that_client
   ```

   Prefer an explicit value: the client sends the two snapshot ticks and the blend fraction it was rendering, and the server clamps them against measured latency. This removes estimation error from jitter.
3. **Clamp the rewind.** Source caps it at one second (`sv_maxunlag`), which is far too lenient for a modern shooter. Start at 200 to 250 ms; past that the high-ping player must lead.
4. **Broad test first.** Sweep the ray against each player's bounds across the rewind window, and rewind only the candidates.
5. **Interpolate between the two recorded ticks** with the same function as the client. Using the nearest tick is wrong by up to half a tick: 8 ms at 64 Hz, about 5 cm on a target running 6 m/s.
6. **Trace, restore, then apply damage in the present.** Current state decides whether the target is still alive or shielded.
7. **Validate the command**: fire rate, ammunition, muzzle origin within reach of the server's position for the shooter, and direction consistent with the last view angles.

## Decisions

| Attack | Treatment |
|---|---|
| Hitscan | Full rewind |
| Fast projectile | Fire it from the rewound time and catch it up over a few ticks, or rewind only the first segment |
| Slow projectile, grenade | No rewind; the target could dodge it |
| Melee | Rewind with a shorter cap, since victims notice being hit from afar |
| Area damage | Present time; use rewound positions for nobody |

**Who loses?** Compensation moves the unfairness from shooter to victim: the target may be behind cover for them and still be hit. Tie the cap, tick rate and interpolation delay to that experience, not to the shooter's alone.

## Pitfalls

- **Forgetting the interpolation delay.** Rewinding by latency alone misses by the buffer, often 30 to 100 ms, and players describe it as "hits only count if I lead a little".
- **Server skeletons in bind pose.** Dedicated servers often skip animation because nothing is rendered. In Unreal set `VisibilityBasedAnimTickOption` to `AlwaysTickPoseAndRefreshBones`; in Unity set the Animator culling mode to Always Animate. Otherwise headshots test a T-pose.
- **Rewinding doors and moving platforms inconsistently.** Decide which world objects are in the history. A shot through a door that has closed since is a typical bug report.
- **Rewinding the shooter too.** Their own position comes from the predicted command, not from history.
- **Artificial lag as an exploit.** A player who holds back packets gains rewind. Use the *minimum* latency of a recent window for the clamp, and flag sudden rises that coincide with fights.
- **Physics engine queries after moving colliders** see stale bounds until transforms are synchronised. Test hitboxes with your own capsule maths instead.

## Verify

- Draw, on the shooter's client, the hitboxes it saw, and those used by the server for the same shot. They coincide within a centimetre or two at 0, 80 and 200 ms.
- A bot that aims exactly at a strafing target hits at the same rate for every ping up to the cap.
- Record both screens side by side for "died behind cover" cases, and measure how long the victim was hidden. It never exceeds cap plus interpolation.
- Send commands with false ticks, origins and rates. All are rejected and counted.

## References

- [Lag compensation in Source](https://developer.valvesoftware.com/wiki/Lag_Compensation)
- [Gabriel Gambetta: lag compensation](https://www.gabrielgambetta.com/lag-compensation.html)
- [Peeking into VALORANT's netcode](https://www.riotgames.com/en/news/peeking-valorants-netcode)
