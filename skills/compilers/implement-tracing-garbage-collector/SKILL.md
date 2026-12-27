---
name: implement-tracing-garbage-collector
description: Build a mark-sweep or copying garbage collector with precise roots, safe allocation points and stress testing. Use when a language runtime leaks cycles under reference counting, when objects vanish or get corrupted at random after a collection, or when adding incremental marking. Not for tuning an existing JVM collector, and not for nursery design; see implement-generational-gc.
license: MIT
metadata:
  subcategory: runtime
  technologies: c, c++, rust
  stage: implement
  level: senior
  environment: any
  tools: address sanitizer
  outputs: collector, root enumeration, gc stress mode, heap verifier
  related: implement-generational-gc, design-bytecode-virtual-machine, tune-jvm-garbage-collectors, find-memory-bugs-with-sanitizers, build-arena-and-pool-allocators
  version: '1.0'
  provenance: original
---

# Implement a tracing garbage collector

End state: a collector that survives running at every single allocation, with a documented rule for how native code keeps values alive.

## Workflow

1. **Choose how roots are found before writing the marker.** It shapes all native code.
   - *Handles or shadow stack*: portable and precise; every native function must follow the discipline.
   - *Conservative stack scan*: easy for embedders, but objects it reaches can never move, and registers must be spilled first (`setjmp`).
   - *Stack maps from the compiler*: precise and fast, only sensible with your own code generator.
2. **Write a non-moving, stop-the-world mark-sweep first.** It exposes rooting errors without pointer updating on top.
3. **Mark with an explicit worklist.** Recursion overflows the C stack on a long linked list. Bound the list, and on overflow set a flag and rescan the heap for marked objects with unmarked children.
4. **Build stress mode now**: a flag that collects on every allocation. Nearly all rooting bugs reproduce deterministically under it.
5. **Trigger by growth, not by a constant**: next threshold = live bytes after collection × a factor (1.5 to 2 is a usual start). Include off-heap memory owned by objects, or a program of small wrappers around large buffers never triggers.
6. **Sweep lazily during allocation** if the pause matters. Sweep cost follows heap size; mark cost follows live data.
7. **Add incremental marking only when pauses are measured as too long**, together with a write barrier.

## Barrier choice for incremental or concurrent marking

| Barrier | Shades | Consequence |
|---|---|---|
| Dijkstra insertion | The newly stored reference | Unbarriered stacks must be rescanned before finishing |
| Yuasa deletion | The overwritten reference | Stacks need a scan at the start; more floating garbage |

In both designs, allocate new objects already marked while marking is active.

## Pitfalls

- **The unrooted temporary.** `cons(alloc(a), alloc(b))` frees the first result if the second allocation collects. Release builds make it worse because the optimiser drops the last stack copy earlier.
- **An object visible before its fields are initialised.** Zero the memory, or fill the fields before anything can allocate.
- **Finalizers resurrect objects.** Run them after marking, re-mark what they reach, and free only in the next cycle. Their order across a cycle is undefined, so document that.
- **Weak maps whose value refers to the key** leak forever if values are marked strongly. They need ephemeron treatment: mark the value only once the key is marked, iterated to a fixed point.
- **Mark bits in object headers** dirty every page, which defeats copy-on-write after `fork`. A side bitmap avoids it.

## Verify

- Run the entire test suite in stress mode under AddressSanitizer, and poison swept cells with `ASAN_POISON_MEMORY_REGION`. Otherwise reused cells hide the bug.
- After each collection in debug builds, walk the heap and assert that every reference points at a live, correctly typed cell.
- Allocate and drop a million-node list and a million-node cycle. Resident memory returns to a plateau across repeated rounds.
- Log pause time, live bytes and freed bytes per cycle, and compare pause with live bytes. Growth with total heap instead means eager sweep dominates.

## References

- [Uniprocessor Garbage Collection Techniques (Wilson)](https://www.cs.cmu.edu/~fp/courses/15411-f14/misc/wilson94-gc.pdf)
- [LLVM: garbage collection safepoints](https://llvm.org/docs/Statepoints.html)
- [AddressSanitizer manual poisoning](https://github.com/google/sanitizers/wiki/AddressSanitizerManualPoisoning)
