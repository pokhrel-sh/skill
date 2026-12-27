---
name: build-inventory-and-item-systems
description: Build inventories with stacks, equipment, containers and trades as validated transactions so items never duplicate or vanish. Use when players find dupe glitches, dragging between slots loses items, stack splitting creates extra units, two clients loot one chest, or unique items lose their durability when moved. Not for defining the item catalogue itself; see implement-data-driven-game-content.
license: MIT
metadata:
  subcategory: core-systems
  technologies: any
  stage: implement
  level: mid
  environment: any
  tools: property-based testing library
  outputs: inventory model, transaction api, conservation tests
  related: implement-data-driven-game-content, build-versioned-save-systems, simulate-game-economies, build-roblox-experiences-securely, write-property-based-tests
  version: '1.0'
  provenance: original
---

# Build inventory and item systems

End state: every change goes through one transaction function that either fully applies or does nothing, and a randomised test proves that total item counts are conserved.

## Workflow

1. **Separate definition from instance.** The definition is immutable (`max_stack`, `weight`, `size`). A slot holds `{def_id, count}`, plus an `instance_id` and mutable data only for items that differ individually (durability, sockets).
2. **Fix the stacking rule**: two stacks merge only when the definition *and* all instance data are equal. An item with mutable state has `max_stack = 1`. Letting damaged swords stack is how durability resets.
3. **Express every operation as a list of deltas** and validate it before writing:

   ```python
   def transact(state, ops):
       draft = state.copy()
       for op in ops:                       # take(slot, n) or put(slot, stack)
           if not draft.apply(op):
               return state, "rejected"     # original untouched
       if not draft.valid():                # capacity, weight, slot type, bound items
           return state, "invalid"
       return draft, "ok"
   ```

   Craft, trade, loot, equip and drag-and-drop all call this. Inventory mutations outside it are bugs.
4. **Treat equipping as a swap in one transaction.** Unequip then equip fails halfway when the bag is full.
5. **Derive stats, never accumulate them.** Recalculate from base plus equipped items on change. `+=` on equip and `-=` on unequip drift apart when a definition is patched in between.
6. **Emit change events after commit**, with the changed slots, and let the UI render from state. The drag ghost is a view: the item stays in its slot until the drop commits.
7. **In multiplayer, send intents** with an operation ID and expected slot version: `move(op_id, from, to, count, version)`. The server applies it, ignores repeated IDs, and rejects stale versions with a fresh snapshot.

## Decisions

| Layout | Choose when | Extra work |
|---|---|---|
| Slots | Quick play, controllers | None |
| Weight list | Many small items, RPG | Sorting and filters are essential |
| Shape grid | Packing is part of the fun | Rotation, auto-arrange, awkward on a gamepad |

**Full inventory** needs one written policy per source: quest rewards go to a mailbox, loot remains in the world, crafting is refused in advance. Never destroy silently.

## Pitfalls

- **Lifting on drag start.** Removing the item from the slot and holding it in the cursor loses it on disconnect, death or scene change.
- **Dropping onto the same slot.** Source equal to destination duplicates or deletes in naive merge code. Test it explicitly.
- **Splitting by rounding.** Halving 5 as `ceil` on both sides yields 6. Compute one side and subtract.
- **Two chests, one database.** Trades between accounts must commit both sides in one transaction, locking them in a fixed order such as by ID to prevent deadlock.
- **Negative or fractional counts** from the client. Reject anything that is not a positive integer up to the source count.
- **World pickups collected twice** in one tick by two players or two colliders. Mark as taken on the server before granting.
- **Save between two halves of an operation.** Snapshot only at transaction boundaries.

## Verify

- Property test: apply 100,000 random operations, including invalid ones. For each definition, items in containers plus the world plus an explicit sink counter stay constant.
- Replay each operation ID twice, and reorder pairs; the final state is the same as for a single delivery.
- Disconnect or kill the process at every step of a drag, trade and craft.
- With the UI open, change the inventory from outside (loot, server correction). Icons, counts and tooltips update, including the item under the cursor.
- Use the screen with only a gamepad, and only touch.

## References

- [Game Programming Patterns: Type Object](https://www.gameprogrammingpatterns.com/type-object.html)
- [Hypothesis stateful testing](https://hypothesis.readthedocs.io/en/latest/stateful.html)
- [Unreal data-driven gameplay elements](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-driven-gameplay-elements-in-unreal-engine)
