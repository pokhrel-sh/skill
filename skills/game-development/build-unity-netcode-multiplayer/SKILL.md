---
name: build-unity-netcode-multiplayer
description: Build Unity multiplayer with Netcode for GameObjects, choosing authority, RPCs and NetworkVariables correctly. Use when players only move on the host, late joiners see wrong state, OnValueChanged does not fire on spawn, clients can call RPCs on objects they do not own, or everything works as host and fails on a dedicated server. Not for engine-neutral prediction; see implement-client-prediction-and-reconciliation.
license: MIT
metadata:
  subcategory: unity
  technologies: unity, netcode for gameobjects, csharp
  stage: implement
  level: senior
  environment: unity editor, dedicated server
  tools: multiplayer play mode, multiplayer tools
  outputs: networked prefabs, authority map, latency test results
  related: implement-client-prediction-and-reconciliation, implement-lag-compensation, reduce-game-network-bandwidth, build-rollback-netcode
  version: '1.0'
  provenance: original
---

# Build Unity Netcode multiplayer

End state: every replicated value has one stated authority, a player joining mid-match sees the same world as everyone else, and the game behaves the same with a dedicated server at 100 ms and 2% loss.

## Discover

- Read the `com.unity.netcode.gameobjects` version. `RequireOwnership` on RPCs is deprecated from 2.7 in favour of `InvokePermission`.
- Decide the topology before writing code: client-server, or distributed authority, where clients own and simulate objects. Do not use the latter for competitive games, because clients are trusted.
- List every piece of state as *persistent* (door open, health) or *momentary* (gunshot sound).

## Workflow

1. **Persistent state goes in `NetworkVariable`, momentary events in RPCs.** Only variables reach late joiners.
2. **Apply the current value on spawn as well as on change.** Initial synchronisation completes before `OnNetworkSpawn`, so a client that only subscribes never hears about it:

   ```csharp
   public override void OnNetworkSpawn() {
       isOpen.OnValueChanged += OnDoorChanged;
       ApplyVisual(isOpen.Value);      // late joiners need this line
   }
   public override void OnNetworkDespawn() => isOpen.OnValueChanged -= OnDoorChanged;
   ```

3. **Send intent, not results.** The client calls `RequestOpenRpc()`, and the server checks distance and state, then writes the variable.
4. **Restrict who may call.** `[Rpc(SendTo.Server)]` defaults to `RpcInvokePermission.Everyone`, unlike the old `[ServerRpc]`, which required ownership. Set `InvokePermission = RpcInvokePermission.Owner` for player actions, and read the sender from `RpcParams`, never from an argument.
5. **Choose movement authority.** `NetworkTransform` is server-authoritative by default, which is why a client-moved player snaps back. Either send input to the server, or set its Authority Mode to Owner and accept that positions can be forged.
6. **Mark per-tick cosmetic RPCs unreliable.** The default is reliable and ordered, so one lost packet delays all that follow.
7. **Register spawnable prefabs** in the network prefab list, and spawn on the server only.

## Pitfalls

- **`Start` and `OnNetworkSpawn` swap order.** For scene-placed objects `Start` runs first; for dynamically spawned ones `OnNetworkSpawn` does. Put network setup in `OnNetworkSpawn` and depend on neither order.
- **Host-only testing.** The host is server and client at once, so missing replication is invisible. `IsServer` and `IsClient` are both true there.
- **Mutating a collection inside a `NetworkVariable`** sends nothing until `CheckDirtyState()` is called. That check walks the entire collection, so use `NetworkList<T>` for large or frequent edits.
- **`SendTo.NotServer` skips the host player.** Use `SendTo.ClientsAndHost` for effects the host should also see.
- **Changing `InLocalSpace` or interpolation at runtime** on a `NetworkTransform` triggers a full state update, visible as a teleport.
- **Client-side physics on server-owned bodies** fights replication. Non-authoritative instances should be kinematic, which `NetworkRigidbody` handles.

## Verify

- Run a dedicated server and two clients, using Multiplayer Play Mode or builds. Neither client is a host.
- Join a third client after doors, pickups and deaths have happened, and compare its scene with the others side by side.
- Repeat with simulated latency and loss from the Multiplayer Tools network simulator, watching for snap-back and duplicate effects.
- From a modified client, call each server RPC on an object it does not own and with absurd arguments. State must not change.

## References

- [RPC attribute and permissions](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.7/manual/advanced-topics/message-system/rpc.html)
- [NetworkVariable](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.7/manual/basics/networkvariable.html)
- [NetworkTransform](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.7/manual/components/helper/networktransform.html)
