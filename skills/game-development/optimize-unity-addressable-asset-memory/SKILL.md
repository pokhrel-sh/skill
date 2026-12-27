---
name: optimize-unity-addressable-asset-memory
description: Cut runtime memory of a Unity project that loads content through Addressables, by fixing bundle grouping, handle leaks, duplicated dependencies and churn. Use when memory does not fall after Addressables.Release, one icon keeps a whole AssetBundle resident, textures appear twice in the Memory Profiler, or a mobile build is killed for memory after several level changes. Not for download or install size; see reduce-game-installation-size.
license: MIT
metadata:
  subcategory: unity
  technologies: unity, addressables, csharp
  stage: optimize
  level: senior
  environment: unity editor, target device
  tools: unity memory profiler, addressables profiler module, addressables report
  outputs: before and after memory snapshots, revised group layout, handle ownership rules
  related: reduce-game-installation-size, set-game-frame-and-memory-budgets, profile-unity-cpu-and-gpu, eliminate-game-frame-hitches
  version: '1.0'
  provenance: original
---

# Optimize Unity Addressable asset memory

End state: leaving a screen or level returns memory to within a small, known margin of where it was before entering, and every resident bundle has a named owner.

## Discover

- Read `Packages/manifest.json` for the Addressables version. The Analyze window was removed during 2.x and restored in 2.3.1, so do not assume it exists; the Addressables Report covers the same questions.
- Search for `LoadAssetAsync`, `InstantiateAsync` and `LoadSceneAsync`, and note who releases each handle. Orphans are usually in code that stores the `Result` and drops the handle.
- Look for `ScriptableObject` catalogues holding direct references. Loading one item database loads every prefab and texture it points at.

## Workflow

1. **Reproduce on a player build.** In the editor, set the Groups window's Play Mode Script to *Use Existing Build*. The default *Use Asset Database* mode bypasses bundles, so every memory symptom disappears.
2. **Take three snapshots** with the Memory Profiler package: before entering the level, inside it, and after leaving and settling. Diff first against third. Whatever remains is the work list.
3. **Attribute each leftover** in the Addressables Profiler module. An asset shown as Released but still resident is being held by a bundle-mate, not by a leak.
4. **Fix ownership first.** Give each screen or level one object that collects its handles and releases them together. Pair `InstantiateAsync` with `ReleaseInstance`; destroying the GameObject leaves you relying on scene unload to balance the count.
5. **Regroup by lifetime**, meaning assets that are loaded and dropped together share a bundle. Grouping by type ("all UI textures") is what pins hundreds of megabytes behind one icon.
6. **Remove duplicates.** Enable *Debug Build Layout* in Preferences > Addressables, build, and open the report. An asset that is not itself addressable is copied into every bundle that references it; make shared ones addressable in their own group.
7. **Convert catalogues** from direct references to `AssetReference` so an entry costs a GUID until used.
8. **Repeat step 2** on the same device and route.

## Decisions

| Bundle Mode | Use when | Cost |
|---|---|---|
| Pack Together | The group is one level or one feature with a single lifetime | One live asset pins everything |
| Pack Together By Label | Variants or chapters load as sets | Labels must be maintained |
| Pack Separately | Large, independently used assets such as characters or music | Each loaded bundle carries its own header and serialized-file overhead, so thousands of tiny ones waste memory |

## Pitfalls

- **Built-in scenes duplicate content.** A texture referenced by a scene in Build Settings and also by a bundle exists twice in memory, as two objects that do not compare equal.
- **Churn between levels.** Releasing level A before loading level B unloads a shared texture and reads it again at once. Load B's shared group first, then release A.
- **`Resources.UnloadUnusedAssets` as the fix.** It can drop unreferenced assets from a live bundle, but it walks the object graph and hitches. Keep it for loading screens.
- **LZMA on local bundles.** It cannot be read in chunks, so opening one decompresses all of it. Use LZ4 locally.
- **Static fields and event subscriptions** keep managed wrappers, and through them native textures, alive after a correct release.

## Verify

- Enter and leave the same level ten times. Total committed memory plateaus after the second pass.
- After returning to the menu, the Profiler module lists only the groups documented as always loaded.
- The report's duplicated-assets section is empty or each remaining entry has a written reason.
- Compare rendered materials before and after regrouping; a missing dependency shows as pink or untextured, not as an exception.

## References

- [Addressables memory management](https://docs.unity3d.com/Packages/com.unity.addressables@2.7/manual/memory-assets.html)
- [Addressables Profiler module](https://docs.unity3d.com/Packages/com.unity.addressables@2.7/manual/ProfilerModule.html)
- [Build layout report](https://docs.unity3d.com/Packages/com.unity.addressables@2.7/manual/BuildLayoutReport.html)
