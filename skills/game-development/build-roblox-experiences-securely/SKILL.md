---
name: build-roblox-experiences-securely
description: Design Roblox remotes, data stores, purchases and physics so exploiters cannot forge money, items or movement. Use when players fly, speed hack, duplicate items or fire RemoteEvents with fake prices, when ProcessReceipt grants twice, or when player data is lost or overwritten after a server hop. Defensive work on your own experience only. Not for frame rate; see optimize-roblox-for-low-end-devices.
license: MIT
metadata:
  subcategory: other-engines
  technologies: roblox, luau
  stage: implement
  level: mid
  environment: roblox studio
  tools: roblox studio, developer console
  outputs: validated remotes, session-locked data layer, exploit test script
  related: optimize-roblox-for-low-end-devices, build-versioned-save-systems, build-inventory-and-item-systems, simulate-game-economies, detect-spam-and-abuse
  version: '1.0'
  provenance: original
---

# Build Roblox experiences securely

End state: the client can only ask, the server decides from its own data, and a crash, server hop or replayed receipt can neither duplicate nor erase anything.

## Discover

- List every `OnServerEvent` and `OnServerInvoke`. For each, write down which arguments the server trusts.
- Check for secrets on the client. Exploiters can decompile any replicated `LocalScript` or `ModuleScript`, including ones that never run. Price tables may be there; admin logic, loot odds and webhook URLs must sit in `ServerScriptService` or `ServerStorage`.
- Find rewards driven by `Touched` or `ProximityPrompt`. Clients can trigger both from any distance at any rate.

## Workflow

1. **Send identifiers, never values**, and validate in this order: rate, type, range, ownership, state.

   ```lua
   BuyItem.OnServerEvent:Connect(function(player, itemId)
       if not rateLimiter:allow(player, "BuyItem") then return end
       if typeof(itemId) ~= "string" or #itemId > 40 then return end
       local item = ItemCatalog[itemId]          -- server-side price
       if not item or not isNearShop(player) then return end
       purchase(player, item)
   end)
   ```

2. **Reject NaN and infinity explicitly.** `n ~= n` detects NaN. NaN fails every comparison, so `if amount > balance then return end` lets it through and it poisons the stored balance.
3. **Choose a movement model.** With default network ownership, the client simulates its own character and nearby unanchored parts. Either check speed and position on the server with tolerance for lag, or adopt server authority (`Workspace.AuthorityMode = Server`), which requires deferred signals, fixed simulation and streaming, plus core logic inside `RunService:BindToSimulation()`.
4. **Save with `UpdateAsync`** and a session lock: store the server's `JobId` and a timestamp in the profile, refuse to load a profile locked elsewhere, and expire stale locks. The transform must not yield and may run more than once.
5. **Handle `ProcessReceipt` idempotently.** Record `PurchaseId` in the same `UpdateAsync` that grants the item, and return `PurchaseGranted` only after that write succeeds. Otherwise return `NotProcessedYet` and Roblox will retry later.
6. **Flush on shutdown** in `game:BindToClose`, saving players in parallel because the time allowed is short.

## Pitfalls

- **`RemoteFunction:InvokeClient` can hang the server thread for good**, because the client may never return. Use events towards clients.
- **Data load failure treated as a new player.** The default profile then overwrites the real one at the next save. Mark the session as unsaveable and tell the player.
- **`SetNetworkOwner(nil)` everywhere** stops physics forgery but makes interactions jitter. Restrict it to objects that decide outcomes.
- **Throttled is not dropped.** Reliable events above roughly 500 requests per second per client, shared by all RemoteEvents, are queued, so spam delays legitimate input. Drop it in your own limiter.
- **`UnreliableRemoteEvent` payloads over 1,000 bytes vanish.** Studio reports it, live players just see missing updates.
- **Client-side anti-cheat** is removable by the person it targets. Treat it as telemetry.

## Verify

- From a test client's command bar, fire every remote with nil, NaN, huge strings, negative numbers, other players' items and 1,000 calls in a loop. No state changes and no server error.
- Join the same account through a fast server hop while the first server is still saving; the inventory is identical and nothing is doubled.
- Kill a server between grant and acknowledgement. The receipt is processed again without a second grant.
- Make data store calls fail in a test place and confirm that nothing is written at exit.

## References

- [Security tactics](https://create.roblox.com/docs/scripting/security/security-tactics)
- [Server authority model](https://create.roblox.com/docs/projects/server-authority)
- [Remote events and callbacks](https://create.roblox.com/docs/scripting/events/remote)
- [Player data and purchasing](https://create.roblox.com/docs/cloud-services/data-stores/player-data-purchasing)
