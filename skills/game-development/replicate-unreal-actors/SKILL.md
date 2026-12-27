---
name: replicate-unreal-actors
description: Replicate Unreal actors with the right mix of properties, RepNotify, RPCs, ownership, dormancy and relevancy. Use when a Server RPC is silently dropped, "No owning connection for actor" is logged, OnRep does not run on the listen server, late joiners miss events, or server net time grows with actor count. Not for character movement correction theory; see implement-client-prediction-and-reconciliation.
license: MIT
metadata:
  subcategory: unreal
  technologies: unreal engine, cpp, blueprint
  stage: implement
  level: senior
  environment: unreal editor, dedicated server
  tools: networking insights, network emulation
  outputs: replicated classes, ownership map, network load measurements
  related: structure-unreal-gameplay-framework, build-unreal-gameplay-ability-system, implement-lag-compensation, reduce-game-network-bandwidth, profile-unreal-with-insights
  version: '1.0'
  provenance: original
---

# Replicate Unreal actors

End state: durable state travels as properties, momentary events as RPCs, clients send only validated requests through actors they own, and idle actors cost the server almost nothing.

## Decisions

| Data | Mechanism |
|---|---|
| Anything a late joiner must see (door open, ammo) | Replicated property with `ReplicatedUsing` |
| Cosmetic and momentary (muzzle flash) | Unreliable NetMulticast |
| Player request | Reliable Server RPC on an actor the client owns |
| Large, frequently edited array | `FFastArraySerializer`, which sends changed items and gives per-item callbacks |
| Seen only by the owner | `COND_OwnerOnly` |

## Workflow

1. **Establish ownership before writing RPCs.** A Server RPC runs only when the caller's connection owns the actor. On a door or chest it is dropped, so route it through the PlayerController or Pawn: `ServerInteract(AActor* Target)`.
2. **Validate on the server**: distance, line of sight, state and rate. Treat every argument as hostile.
3. **Register properties** in `GetLifetimeReplicatedProps` and call `Super`. Forgetting `Super` silently disables the parent's replication.
4. **Call the notify yourself on the server.** In C++, `OnRep_X` fires on clients only; in Blueprint, the Set node also triggers it on the server. Porting a Blueprint to C++ therefore breaks the listen-server host's visuals.
5. **Adopt push model for quiet actors.** Set `Params.bIsPushBased = true` with `DOREPLIFETIME_WITH_PARAMS_FAST`, call `MARK_PROPERTY_DIRTY_FROM_NAME` after each write, and enable `net.IsPushModelEnabled=1`.
6. **Make static things dormant.** Placed actors start as `DORM_Initial`. Call `FlushNetDormancy()` *before* changing a property: waking reinitialises the comparison state from current values, so a change made earlier is never sent.
7. **Tune frequency and relevancy** per class. From 5.5 use `SetNetUpdateFrequency()` rather than the member; use `ForceNetUpdate()` for the rare urgent change.

## Pitfalls

- **Multicast as state.** Players who join later, or were out of relevancy range, never receive it. The door then looks shut and blocks nobody.
- **Reliable RPCs in Tick.** The reliable buffer overflows and the engine closes that client's connection. Send input unreliably with redundancy.
- **`OnRep` order between actors is undefined**, and a replicated pointer can be null when its notify runs because the target has not arrived. Handle both orders.
- **Setting a property twice in one frame** replicates only the last value. Use a counter if each occurrence matters.
- **Predicted values that match the server's** do not trigger the notify unless declared with `REPNOTIFY_Always`.
- **Single-process PIE shares statics and singletons** between server and clients, hiding missing replication. Turn off *Run Under One Process*.
- **Iris is opt-in and still documented as Experimental in 5.9.** Do not switch a shipping project to it without checking custom serializers and Replication Graph use.

## Verify

- Run a dedicated server and two clients in separate processes with lag and packet loss emulation enabled.
- Join late and walk far away and back. All door, pickup and health state matches.
- Remove the client-side checks and call each Server RPC from across the map; the server refuses.
- Capture with `-NetTrace=1 -trace=net` and list the top actors by bits, then confirm that idle ones disappear from the server's per-frame replication list.
- Look at a remote player on screen while tuning update rates; numbers will not reveal stutter.

## References

- [Replicate actor properties](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicate-actor-properties-in-unreal-engine)
- [Remote procedure calls](https://dev.epicgames.com/documentation/en-us/unreal-engine/remote-procedure-calls-in-unreal-engine)
- [Actor network dormancy](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-network-dormancy-in-unreal-engine)
- [Introduction to Iris](https://dev.epicgames.com/documentation/en-us/unreal-engine/introduction-to-iris-in-unreal-engine)
