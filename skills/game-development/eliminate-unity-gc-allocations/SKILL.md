---
name: eliminate-unity-gc-allocations
description: Find and remove per-frame managed allocations in Unity C# so garbage collection stops causing spikes. Use when the Profiler shows GC.Alloc in Update, GC.Collect or GC.Incremental spikes, stutter every few seconds, or a hot loop full of LINQ, closures, string building or RaycastAll. Not for hitches from shader compilation or loading; see eliminate-game-frame-hitches.
license: MIT
metadata:
  subcategory: unity
  technologies: unity, csharp
  stage: optimize
  level: mid
  environment: unity editor, target device
  tools: unity profiler, unity test framework
  outputs: allocation-free hot paths, allocation regression tests
  related: profile-unity-cpu-and-gpu, eliminate-game-frame-hitches, build-unity-dots-ecs-systems, optimize-unity-addressable-asset-memory
  version: '1.0'
  provenance: original
---

# Eliminate Unity GC allocations

End state: steady-state gameplay allocates 0 B per frame in a development player, and a test fails when that regresses.

## Workflow

1. **Measure in a development build.** Some allocations exist only in the editor: `GetComponent<T>()` on a missing component allocates there to build its helpful error object, and does not in a player.
2. **Sort the CPU Hierarchy view by GC Alloc**, then enable the Profiler's *Call Stacks* option for `GC.Alloc`. It gives the allocating line at far lower distortion than Deep Profile.
3. **Fix by frequency, not size.** 40 B every frame in 300 enemies matters; 2 MB during a load screen does not.
4. **Replace the source** using the table below.
5. **Pool what must be created** with `UnityEngine.Pool.ObjectPool<T>`, and prewarm it during load so the first wave does not pay.
6. **Lock it in** with a test:

   ```csharp
   using Is = UnityEngine.TestTools.Constraints.Is;

   [Test]
   public void SteeringTickDoesNotAllocate() {
       steering.Tick(0.02f);   // warm up: static init and first-use caches allocate
       Assert.That(() => steering.Tick(0.02f), Is.Not.AllocatingGCMemory());
   }
   ```

7. **Track it on device** with `ProfilerRecorder.StartNew(ProfilerCategory.Memory, "GC Allocated In Frame")` in the debug overlay.

## Decisions

| Source | Replacement |
|---|---|
| `Physics.RaycastAll`, `OverlapSphere` | `RaycastNonAlloc`, `OverlapSphereNonAlloc` with a reused buffer; a full buffer means dropped hits, so check the count |
| `GetComponents<T>()`, `mesh.vertices`, `Input.touches` | List overloads, `GetVertices(list)`, `Input.GetTouch(i)`; each array property copies on every read |
| `obj.tag == "Enemy"`, `obj.name` | `CompareTag`; cache the name |
| Lambda capturing a local | Static lambda with a state argument, or a cached delegate |
| `foreach` over `IEnumerable<T>` or `IList<T>` | Iterate the concrete `List<T>`, whose enumerator is a struct |
| `yield return new WaitForSeconds(x)` | Cache the instance, or use `Awaitable` in Unity 6 |
| Score text rebuilt each frame | Update only when the value changes; TextMeshPro `SetText("{0}", value)` |

## Pitfalls

- **Awaiting an `Awaitable` twice.** Instances return to a pool once awaited, so a stored one may already belong to another caller. The result is a deadlock or wrong resume, not an allocation warning.
- **Incremental GC hides the cost instead of removing it.** It is on by default, spreads marking over frames and adds write barriers. If references change faster than marking completes, it falls back to a full stop-the-world collection.
- **`renderer.material` clones the material.** That is a native leak as well as an allocation. Use `sharedMaterial` or a `MaterialPropertyBlock`; the latter opts the renderer out of SRP Batcher batching.
- **Pools that keep state.** A bullet returns with its old trail, velocity or event subscribers. Reset in the pool's get callback, not in the caller.
- **The managed heap does not normally shrink.** One huge parse at startup raises the ceiling for the whole session; stream large JSON.
- **Disabling collection** through `GarbageCollector.GCMode` only suits short, bounded sections. An allocation you missed then grows until the OS ends the process.

## Verify

- A five-minute gameplay capture on the slowest device shows no `GC.Alloc` samples in per-frame code outside documented exceptions.
- 99th-percentile frame time before and after, on the same route.
- Play the pooled effects at high rate and look for stale trails, wrong colours or particles that begin mid-life.

## References

- [Garbage collection modes](https://docs.unity3d.com/6000.0/Documentation/Manual/performance-incremental-garbage-collection.html)
- [Introduction to Awaitable](https://docs.unity3d.com/6000.0/Documentation/Manual/async-awaitable-introduction.html)
- [ObjectPool scripting reference](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Pool.ObjectPool_1.html)
