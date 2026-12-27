---
name: balance-unreal-blueprints-and-cpp
description: Decide what belongs in C++ and what in Blueprint in an Unreal project, then move logic across that line without breaking assets. Use when Blueprint Tick is expensive, one Blueprint loads half the game through casts, designers are blocked on programmers, renamed C++ properties lost their Blueprint values, or binary Blueprint merges keep conflicting.
license: MIT
metadata:
  subcategory: unreal
  technologies: unreal engine, blueprint, cpp
  stage: design
  level: mid
  environment: unreal editor
  tools: unreal insights, reference viewer, size map
  outputs: cpp and blueprint boundary rules, migrated base classes, redirects
  related: structure-unreal-gameplay-framework, profile-unreal-with-insights, build-unreal-gameplay-ability-system, implement-data-driven-game-content
  version: '1.0'
  provenance: original
---

# Balance Unreal Blueprints and C++

End state: C++ defines types, rules and hot loops; Blueprint subclasses supply assets, tuning and presentation; and moving one function never silently resets data in existing assets.

## Decisions

| Put it in | When |
|---|---|
| C++ | Runs every frame over many objects, is replicated or saved, is used by other C++, or needs a unit test |
| Blueprint | References meshes, sounds or curves; is a one-off sequence of events; is tuned daily by designers |
| Data asset or table | It differs only in values, not in behaviour |

A Blueprint graph that responds to an event a few times a second is not a performance problem. Rewrite what the profiler names, not what looks untidy.

## Workflow

1. **Profile with Blueprint names visible.** Run with `-statnamedevents` and trace in Unreal Insights to see which Blueprint functions cost time.
2. **Insert a C++ parent, then reparent.** Create `AEnemyBase : ACharacter`, reparent `BP_Enemy` to it, and move members one at a time. Existing placed instances keep working.
3. **Move variables before functions.** A C++ property with the same name as a Blueprint variable is a conflict, and the variable gets renamed on compile. Rename the Blueprint one first, add the C++ property, copy the values, then delete the old.
4. **Expose narrow hooks.** Use `BlueprintCallable` for verbs, `BlueprintImplementableEvent` for optional presentation such as `OnHit`, and `BlueprintNativeEvent` when C++ supplies a default in `Name_Implementation`.
5. **Pass data out through events**, so C++ calls `OnHealthChanged(Old, New)` and the Blueprint plays effects. C++ should never look up a Blueprint asset by path.
6. **Record renames** in `Config/DefaultEngine.ini`:

   ```ini
   [CoreRedirects]
   +PropertyRedirects=(OldName="/Script/MyGame.EnemyBase.Speed",NewName="/Script/MyGame.EnemyBase.MoveSpeed")
   +ClassRedirects=(OldName="/Script/MyGame.OldEnemy",NewName="/Script/MyGame.EnemyBase")
   ```

7. **Turn off unused ticks**: `PrimaryActorTick.bCanEverTick = false` in the C++ base, and timers or events in place of polling.

## Pitfalls

- **Casting to a Blueprint class hard-loads it** and everything it references. `Cast To BP_Player` in a door pulls the player's meshes into every level with a door. Cast to the C++ base or an interface, and confirm with Size Map.
- **Pure nodes run once per consumer.** A costly pure function wired to three execution nodes executes three times; feeding a loop's array input can re-evaluate it on each iteration. Cache the result, or untick Pure.
- **Live Coding does not cover layout changes.** After editing `UPROPERTY` declarations, headers or constructor defaults, close the editor and rebuild. Saving assets with a half-patched class can write wrong values.
- **Changing a C++ default does not reach every asset.** Blueprints and placed instances that already overrode it keep the old number.
- **Missing redirect equals data loss.** Unknown properties are dropped at load and gone permanently after the next save.
- **Blueprints cannot be merged as text.** Require exclusive checkout or file locking, and keep graphs small enough to have one owner.
- **Nativization is not an option.** That UE4 feature does not exist in UE5.

## Verify

- Compare the traced cost of the migrated functions in a packaged build before and after, at the same enemy count.
- After a rename, load and resave the affected assets with the redirect present and diff the values in the property matrix.
- Size Map of each core Blueprint no longer includes unrelated characters or levels.
- A designer changes a tuning value and a hit effect without a programmer or a recompile.
- Run the level and watch the reparented actors: collision, materials and animation still match the originals.

## References

- [Blueprint best practices](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine)
- [Core redirects](https://dev.epicgames.com/documentation/en-us/unreal-engine/core-redirects-in-unreal-engine)
- [Exposing C++ to Blueprint](https://dev.epicgames.com/documentation/en-us/unreal-engine/exposing-gameplay-elements-to-blueprints-visual-scripting-in-unreal-engine)
