---
name: design-conflict-free-replicated-data
description: Choose and combine CRDTs so replicas that write offline or in several regions merge automatically, and recognise the invariants they cannot protect. Use when designing offline-first sync, multi-region counters or carts, when last-write-wins loses edits, when deleted items come back after sync, or when document size grows without end. Not for the server that relays live edits; see build-collaborative-editing-backend.
license: MIT
metadata:
  subcategory: distribution
  technologies: yjs, automerge, riak, redis
  stage: design
  level: staff
  environment: distributed or offline-first
  tools: property-based test library
  outputs: per-field merge semantics, invariant exceptions, tombstone policy, convergence tests
  related: build-collaborative-editing-backend, choose-consistency-models, design-multi-region-active-active, write-property-based-tests, build-offline-first-mobile-sync
  version: '1.0'
  provenance: original
---

# Design conflict-free replicated data

End state: every field has a merge rule that a product person agreed to, all replicas converge whatever the delivery order, and rules that merging cannot keep are handled elsewhere.

## Decisions

**Check first that you need it.** With a reachable server, version checks and a rejected stale write are simpler. CRDTs pay off when a write must be accepted without coordination.

**Choose per field, not per document.**

| Meaning | Type | Merge result to confirm with product |
|---|---|---|
| Scalar such as a title | Last-writer-wins register | One edit silently disappears |
| Scalar where loss is unacceptable | Multi-value register | Both kept, UI asks |
| Likes, stock movements | PN-counter | Sum of all changes |
| Tags, cart lines | Observed-remove set | Concurrent add and remove: add wins |
| Prose, ordered lists | Sequence CRDT | Interleaved, but no characters lost |
| Structured record | Map of the above | Concurrent delete and edit needs an explicit choice |

**Merging cannot protect** an upper or lower bound (balance not negative), uniqueness (one owner of a username), or a reference that must exist. Two replicas can each accept a valid write whose merge breaks the rule. For those, coordinate that single operation, split the allowance in advance (each region gets a share of the stock), or accept the violation and compensate.

## Workflow

1. **Write concurrent scenarios in plain words** for each field and have the product owner pick the result. "Converges" does not mean "is what the user wanted".
2. **Use an established library** such as Yjs or Automerge for text and nested documents. Own implementations are realistic for counters, registers and simple sets.
3. **Give every replica a unique ID per session** and never reuse it. Two replicas with the same ID, for example from a cloned device backup, generate the same operation IDs and diverge without an error. Yjs assigns `clientID` randomly; do not set it to the user's ID.
4. **Use logical or hybrid clocks for last-writer-wins**, with the replica ID as tie-breaker. With wall clocks, a phone set one day ahead wins for a day.
5. **Synchronise by difference.** Exchange a state vector, then send what is missing: in Yjs, `Y.encodeStateAsUpdate(doc, remoteStateVector)`. Persist updates append-only and merge them periodically.
6. **Plan tombstones.** Removals must be remembered until every replica has seen them. Set a horizon, such as 90 days, after which an absent replica must discard local state and reload in full. Purging earlier makes deleted items return.
7. **Validate after merge on the server**, and issue a corrective operation when the merged state violates a rule. Do not reject the update, or that client never converges.

## Pitfalls

- **Seeding initial content on each client.** Two clients that both insert the default text get it twice after merging. Create the document once, on one side, and distribute it.
- **Moves modelled as delete plus insert** duplicate the item when two people move it at once. Store position as a field on the item, using fractional indexes.
- **Read, add one, write** on a register is not a counter; concurrent increments collapse into one.
- **Undo** must reverse the user's own operations, not restore an old state that wipes others' edits.
- **Access control.** A merged history contains deleted text. Removing something for legal reasons needs a new document from current state.

## Verify

- Property test: generate random operations on three replicas, deliver them shuffled and duplicated, and assert equal final state.
- Keep a device offline past the tombstone horizon, then reconnect. No deleted entry returns.
- Track encoded document size against visible size over months of real editing, and set a compaction threshold.
- Run the agreed scenarios as tests with their expected human-readable results.

## References

- [Conflict-free Replicated Data Types, Shapiro et al.](https://inria.hal.science/inria-00555588)
- [crdt.tech papers and implementations](https://crdt.tech/papers.html)
- [Yjs document updates](https://docs.yjs.dev/api/document-updates)
