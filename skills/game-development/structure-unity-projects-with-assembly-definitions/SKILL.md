---
name: structure-unity-projects-with-assembly-definitions
description: Split a Unity codebase into assembly definitions that shorten compile times and enforce dependency direction. Use when every script edit recompiles everything, gameplay code cannot be unit tested, UnityEditor references break player builds, or adding an asmdef caused "The type or namespace name could not be found" errors. Not for splitting content into bundles; see optimize-unity-addressable-asset-memory.
license: MIT
metadata:
  subcategory: unity
  technologies: unity, csharp
  stage: design
  level: mid
  environment: unity editor
  tools: unity editor
  outputs: asmdef graph, migrated folders, test assemblies
  related: eliminate-unity-gc-allocations, architect-game-state-and-scenes, run-game-build-pipelines, automate-game-playtesting
  version: '1.0'
  provenance: original
---

# Structure Unity projects with assembly definitions

End state: a small acyclic graph of assemblies in which editing a leaf feature recompiles only that feature, and gameplay rules can be tested without a scene.

## Discover

- List third-party code sitting loose under `Assets/`. It compiles into `Assembly-CSharp`, and custom assemblies cannot reference `Assembly-CSharp`.
- Record a baseline: change one line in a hot file and time from focus to ready. Separate compile time from domain reload, since asmdefs only fix the first.
- Find serialized type names that contain an assembly: `[SerializeReference]` data, `UnityEvent` targets, `Type.GetType` strings and `link.xml`.

## Workflow

1. **Go from the bottom up.** The first asmdef must be code that depends on nothing of yours (math, utilities), then core gameplay, then features. Starting with a feature forces everything it touches to move at once.
2. **Wrap vendored plugins** in their own asmdef before moving code that uses them.
3. **Name assemblies after their root namespace** and store it in the file:

   ```json
   {
     "name": "Game.Combat",
     "rootNamespace": "Game.Combat",
     "references": ["Game.Core"],
     "autoReferenced": false,
     "noEngineReferences": false
   }
   ```

4. **Handle every `Editor` folder** under a new asmdef. The special folder name stops working there, so its scripts join the runtime assembly and the player build fails on `UnityEditor`. Add a second asmdef inside it with `"includePlatforms": ["Editor"]`.
5. **Break cycles with an interface or event** owned by the lower assembly. Unity rejects circular references outright.
6. **Set `autoReferenced` to false** as soon as nothing in `Assembly-CSharp` needs the assembly. While it is true, each edit also recompiles the predefined assemblies.
7. **Add test assemblies** next to each feature, and expose internals with `InternalsVisibleTo`.
8. **Commit asset resaves separately** from code moves so that a broken reference can be bisected.

## Decisions

- **How many?** Start with Core, one per large feature, UI, Editor and Tests. Beyond a few dozen, per-assembly overhead and reference upkeep erode the gain; split further only where a timing shows a frequently edited assembly with many dependents.
- **Optional packages**: use *Version Defines* to create a symbol when the package is present, and list that symbol under *Define Constraints* so the integration assembly is skipped when it is absent.
- **Pure rules**: `noEngineReferences: true` proves an assembly has no engine dependency and allows it to be shared with a dedicated server.
- **Scripts that must stay in place** but belong to another assembly: an Assembly Definition Reference (`.asmref`).

## Pitfalls

- **`[SerializeReference]` fields turn null after a move.** Ordinary MonoBehaviour links use the script GUID in the `.meta` and survive; managed references store the assembly name. Add `[MovedFrom]` before moving, then resave the assets.
- **Moving files outside the editor** without their `.meta` breaks every scene reference to them.
- **Blaming compilation for reload.** If the time is in domain reload, look at static constructors and `[InitializeOnLoad]`. Unity 6.6 projects default to entering Play mode without a domain reload, which exposes statics that never reset.
- **An assembly reports no errors but its code never runs.** An unmet define constraint silently excludes the whole assembly.
- **IL2CPP stripping** can remove a now separate assembly that is reached only by reflection. Preserve it in `link.xml`.

## Verify

- Repeat the timing from Discover for one leaf file and one Core file, and record both.
- Build a player for each target platform. Editor compilation alone does not catch `UnityEditor` leaks.
- Open every scene and prefab in a batch run and fail on "missing script" or missing-type warnings.
- Adding a deliberate upward reference produces a compile error.

## References

- [Introduction to assemblies in Unity](https://docs.unity3d.com/6000.0/Documentation/Manual/assembly-definitions-intro.html)
- [Referencing assemblies](https://docs.unity3d.com/6000.0/Documentation/Manual/assembly-definitions-referencing.html)
- [Conditionally including assemblies](https://docs.unity3d.com/6000.0/Documentation/Manual/assembly-definition-includes.html)
