---
name: build-unity-dots-ecs-systems
description: Write Unity Entities (DOTS) components, bakers, systems and Burst jobs that stay parallel and avoid sync points. Use when porting thousands of MonoBehaviours to ECS, when jobs run no faster than the main thread, when structural changes stall frames, or when Entities.ForEach and IAspect give obsolete warnings. Not for choosing or writing an ECS outside Unity; see design-entity-component-systems.
license: MIT
metadata:
  subcategory: unity
  technologies: unity, entities, burst, csharp
  stage: implement
  level: senior
  environment: unity editor
  tools: entities archetypes window, unity profiler, burst inspector
  outputs: components, bakers, burst-compiled systems
  related: design-entity-component-systems, eliminate-unity-gc-allocations, profile-unity-cpu-and-gpu, implement-steering-and-crowds
  version: '1.0'
  provenance: original
---

# Build Unity DOTS ECS systems

End state: hot systems are Burst jobs scheduled across worker threads, structural changes happen at one or two known points per frame, and chunks are nearly full.

## Discover

- Check the `com.unity.entities` version. `Entities.ForEach` and `IAspect` are obsolete since 1.4 and scheduled for removal, so write new code with `IJobEntity`, `SystemAPI.Query` and plain components.
- Confirm the profile actually shows many similar objects running the same logic. ECS will not repair a game limited by rendering or by one expensive pathfinder.

## Workflow

1. **Design components from access patterns.** Data read together in the hottest job goes together; rarely touched data goes on a separate component or entity. A chunk is 16 KiB and holds at most 128 entities, so entities over 128 bytes start to lower the count per chunk.
2. **Bake with the narrowest transform flags.** `GetEntity(TransformUsageFlags.Dynamic)` for movers, `Renderable` for static visuals, `None` for pure data. Everything Dynamic adds transform components and work to each entity.
3. **Write unmanaged systems and jobs:**

   ```csharp
   [BurstCompile]
   partial struct MoveJob : IJobEntity {
       public float Dt;
       void Execute(ref LocalTransform t, in Velocity v) => t.Position += v.Value * Dt;
   }

   [BurstCompile]
   partial struct MoveSystem : ISystem {
       [BurstCompile]
       public void OnUpdate(ref SystemState state) =>
           new MoveJob { Dt = SystemAPI.Time.DeltaTime }.ScheduleParallel();
   }
   ```

4. **Queue structural changes** in an entity command buffer from an existing system such as `EndSimulationEntityCommandBufferSystem`, not a new playback point per feature. In parallel jobs pass `[ChunkIndexInQuery]` as the sort key so playback is deterministic.
5. **Toggle state with `IEnableableComponent`** when it flips often. Adding and removing a tag moves the entity to another chunk and forces a sync point each time.
6. **Check the Archetypes window** for many chunks with few entities, then find the cause.

## Decisions

| Need | Use |
|---|---|
| Per-entity work in bulk | `IJobEntity` with `ScheduleParallel` |
| A handful of entities, or managed calls | `SystemAPI.Query` on the main thread |
| Random access to other entities | `ComponentLookup<T>`, read-only where possible |
| Variable-length data | `DynamicBuffer<T>`; lower `InternalBufferCapacity` when lists usually spill, or the reserved chunk space is wasted |

## Pitfalls

- **Main-thread queries wait for jobs.** A `SystemAPI.Query` that writes a component completes every scheduled job touching it. One debugging system can serialise the frame.
- **Shared components as grouping keys.** Each distinct value gets its own chunks. A unique value per entity means one 16 KiB chunk per entity.
- **`ComponentLookup` writes in a parallel job** need `[NativeDisableParallelForRestriction]`, which disables the check, not the race. Accumulate into a buffer and apply it in a second job.
- **Judging speed in the editor** with Jobs safety checks and leak detection on. They can hide the entire gain.
- **`Allocator.TempJob` containers** must be disposed within four frames, or the leak appears far from its cause.
- **`EntityManager` references held across a structural change** are invalid afterwards; fetch `RefRW` and buffers again.

## Verify

- The Profiler Timeline shows the job on several workers, tagged Burst, with no long `JobHandle.Complete` on the main thread.
- Compare a release player against the MonoBehaviour version at the target entity count, and at a tenth of it.
- Archetypes window: unused entity slots are a small fraction for the most common archetypes.
- Watch the running scene. A missing `LocalToWorld` or wrong bake flag leaves entities at the origin with no error.

## References

- [Entities package manual](https://docs.unity3d.com/Packages/com.unity.entities@1.4/manual/index.html)
- [Manage chunk allocations](https://docs.unity3d.com/Packages/com.unity.entities@1.4/manual/performance-chunk-allocations.html)
- [Entity command buffers](https://docs.unity3d.com/Packages/com.unity.entities@1.4/manual/systems-entity-command-buffers.html)
