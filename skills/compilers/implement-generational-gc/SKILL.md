---
name: implement-generational-gc
description: Add a nursery, promotion policy and old-to-young write barrier to an existing tracing collector. Use when most allocations die young yet every collection scans the full heap, when minor collections free objects that are still referenced from old ones, or when nursery pauses are unexpectedly long. Not for a first collector; see implement-tracing-garbage-collector.
license: MIT
metadata:
  subcategory: runtime
  technologies: c, c++, rust
  stage: implement
  level: staff
  environment: any
  tools: perf
  outputs: nursery allocator, write barrier, remembered set, heap verifier
  related: implement-tracing-garbage-collector, build-baseline-jit-compiler, tune-jvm-garbage-collectors, optimize-cpp-cache-locality
  version: '1.0'
  provenance: original
---

# Implement a generational garbage collector

End state: minor collections whose cost follows nursery survivors, with a barrier proven complete by a heap verifier.

## Discover

- **Measure survival before building anything.** In the existing collector, tag objects with an allocation epoch and record what fraction is alive after the next 1, 4 and 16 MB of allocation. If more than about a quarter survives 4 MB, generations will copy a lot and gain little.
- List every place that writes a reference into the heap: interpreter store opcodes, native library code, `memcpy` of arrays, hash table resizing, JIT stubs. Each is a potential missing barrier.
- Find code that relies on stable addresses: identity hashes, raw pointers held across calls, foreign interfaces. A copying nursery breaks all of them.

## Workflow

1. **Give the nursery a bump allocator** with one limit check. Setting the limit to zero is a cheap way to force a safepoint from another thread.
2. **Add the barrier to all stores while still using full collections.** Behaviour must not change; only then rely on it.
3. **Pick the remembered set** from the table below.
4. **Collect the nursery** from roots plus the remembered set, copying survivors with forwarding pointers left in the old location.
5. **Promote by age, not at once.** Objects allocated just before a collection have had no time to die. One extra survivor round usually removes most of the mistaken promotions.
6. **Send large objects straight to the old space**, and treat them as remembered if they are created with young references inside.
7. **Size the nursery by experiment**, starting near the per-core L2 or L3 share. Plot total GC time against size; a minor pause depends on survivors, so a larger nursery often lowers both pause frequency and copying.

## Decisions

| Structure | Barrier cost | Minor collection cost | Fits |
|---|---|---|---|
| Card table | A shift and a byte store, no branch | Scans dirty cards, needs object starts per card | Large arrays, simple JIT code |
| Object log (store buffer) | Branch on a "logged" bit | Rescans whole logged objects | Many small objects |
| Slot log | Branch plus append | Exact slots, may hold duplicates | Few old-to-young stores |

## Pitfalls

- **A skipped barrier is safe only for a store into an object still in the nursery with no allocation in between.** One collection between creation and initialisation promotes the object and invalidates the assumption.
- **Neighbouring cards share a cache line.** Many threads dirtying them causes false sharing; test the card before writing it. HotSpot exposes this as `-XX:+UseCondCardMark`.
- **Huge pointer arrays** marked by object get rescanned completely on each minor cycle. Use cards or chunk the array.
- **Nepotism**: a dead old object keeps young ones alive until a major collection. Memory that falls only after a full GC is this, not a leak.
- **Major collection needs the nursery as roots**, or it frees old objects that only young ones reference. Emptying the nursery first is the simple answer.

## Verify

- Before every minor collection in debug builds, scan the whole old space and assert that each old-to-young reference is covered by the remembered set. It names the exact slot where a barrier is missing.
- Run with a tiny nursery (a few kilobytes) to multiply collections.
- Write-protect the evacuated half after copying, so a stale pointer faults at its use.
- Compare total GC time, maximum pause and mutator throughput against the non-generational build. The barrier can cost more than the collections save, and only the throughput number shows it.

## References

- [Generation Scavenging (Ungar, 1984)](https://dl.acm.org/doi/10.1145/800020.808261)
- [HotSpot GC tuning guide: generations](https://docs.oracle.com/en/java/javase/21/gctuning/garbage-collector-implementation.html)
- [V8: the Orinoco parallel scavenger](https://v8.dev/blog/orinoco-parallel-scavenger)
