---
name: implement-data-driven-game-content
description: Move weapons, enemies, waves and quests out of code into validated data with stable IDs, inheritance rules and hot reload. Use when designers need a programmer to change damage numbers, each new enemy is a subclass, a typo in a spreadsheet crashes the game at runtime, or two people cannot edit balance values at once. Not for runtime ownership of items; see build-inventory-and-item-systems.
license: MIT
metadata:
  subcategory: core-systems
  technologies: any, unity, unreal engine, godot
  stage: design
  level: mid
  environment: any
  tools: schema validator
  outputs: content schemas, import pipeline, content validation in ci
  related: build-inventory-and-item-systems, build-versioned-save-systems, support-game-modding, balance-games-with-simulation-and-telemetry, balance-unreal-blueprints-and-cpp
  version: '1.0'
  provenance: original
---

# Implement data-driven game content

End state: a designer adds a weapon by adding data, sees it in the running game within seconds, and a broken reference fails the build with a file and field name instead of failing in play.

## Decisions

| Content varies in | Represent as |
|---|---|
| Numbers and asset links | Rows or data assets |
| Combination of known behaviours | List of typed effect records: `{type: "burn", dps: 4, seconds: 3}` |
| Sequencing and conditions | Small state graph or behaviour tree asset |
| Genuinely new behaviour | Code, exposed as one more effect type |

Stop there. When data grows variables, loops and expressions, it has become a scripting language without a debugger; embed a real one instead.

| Source of truth | Good for | Weak at |
|---|---|---|
| Spreadsheet export | Balancing hundreds of comparable rows | Nested structures, review diffs |
| Text files (JSON, TOML) | Review, merging, modding | Asset pickers |
| Engine assets (`ScriptableObject`, `UDataAsset`, `Resource`) | References, inspector editing | Bulk edits, merging binary assets |

Choose one per content type. Two editable copies always diverge.

## Workflow

1. **Implement three deliberately different examples by hand** before writing a schema. One example yields a schema that fits only itself.
2. **Assign permanent string IDs** such as `weapon.shotgun_t2`. Saves, telemetry and mods will hold them forever, so names shown to players live in localisation keys.
3. **Define the schema with units in the field names** (`cooldown_ms`, `range_m`) and with allowed ranges.
4. **Validate in three passes**: shape, references (each ID resolves, each asset exists), then rules ("time to kill lies between 0.4 and 4 s", "each loot table sums to 1", "every quest can be reached"). The third catches what costs money.
5. **Compile to a runtime form**: resolve inheritance, replace IDs with handles, precompute lookups. The game never parses source files in a frame.
6. **Hot reload by swapping definitions behind handles.** Live instances hold a handle and their mutable state, not a copy of the stats.
7. **Print a balance table** from the compiled data (damage per second, cost per effect) as a build output for review.

## Pitfalls

- **Mutating shared definitions.** Reducing `weaponData.ammo` changes every gun, and in the Unity editor the change to a `ScriptableObject` persists after Play mode ends.
- **Deep inheritance between records.** Nobody can predict what editing `base_enemy` affects. Limit to one parent level, and show resolved values with their origin.
- **Ambiguous list overrides.** Decide whether a child's list replaces or appends, and make it explicit in the syntax.
- **Spreadsheet coercion.** `1-2` turns into a date and `1E5` into a number. Export as plain text and validate types.
- **Missing optional fields defaulting to zero** gives an enemy with 0 health that dies at spawn. Require fields unless the default is genuinely meaningful.
- **Direct asset references in a master table** load every model as soon as the table loads. Use soft or lazy references.

## Verify

- Introduce ten faults (unknown ID, wrong unit, cycle, missing asset, duplicate ID). CI rejects each, naming the file and field.
- Change a value while the game runs and observe it on a live enemy without a restart.
- Spawn every definition once in a headless test and run it for ten seconds.
- Have a designer add a new item unaided, and time it.
- View every new item in the game at its real scale, since a valid asset path can still point to the wrong model.

## References

- [Game Programming Patterns: Type Object](https://www.gameprogrammingpatterns.com/type-object.html)
- [Unreal data-driven gameplay elements](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-driven-gameplay-elements-in-unreal-engine)
- [Godot resources](https://docs.godotengine.org/en/stable/tutorials/scripting/resources.html)
