---
name: build-unreal-gameplay-ability-system
description: Set up and extend Unreal's Gameplay Ability System with correct ownership, attributes, effects and prediction. Use when abilities do not activate on clients, "Can't activate LocalOnly or LocalPredicted ability" appears, attributes lag behind on the owning client, health exceeds its maximum, cooldowns desync, or you are deciding whether a project needs GAS at all.
license: MIT
metadata:
  subcategory: unreal
  technologies: unreal engine, gameplay ability system, cpp
  stage: implement
  level: senior
  environment: unreal editor, dedicated server
  tools: showdebug abilitysystem, gameplay debugger
  outputs: ability system component setup, attribute sets, effects, predicted abilities
  related: replicate-unreal-actors, structure-unreal-gameplay-framework, implement-data-driven-game-content, implement-client-prediction-and-reconciliation
  version: '1.0'
  provenance: original
---

# Build an Unreal Gameplay Ability System

End state: abilities activate without visible delay on the owning client, the server decides the result, and buffs, costs and cooldowns are data in effects rather than timers in characters.

## Decisions

- **Use GAS when** there are many abilities that stack, block or cancel each other, or multiplayer prediction is needed. For a single-player game with three verbs, components and data assets are less work.
- **Where the component lives**: on `PlayerState` for heroes, so that attributes and granted abilities survive respawn; on the Pawn for AI.

| Replication mode | For |
|---|---|
| Full | Single player |
| Mixed | Player-controlled in multiplayer: effects replicate to the owner, only tags and cues to others |
| Minimal | AI in multiplayer |

## Workflow

1. **Implement `IAbilitySystemInterface`** on both the owner and the avatar. Engine code finds the component through it, not by searching components.
2. **Initialise on both sides**, after possession:

   ```cpp
   void AHero::PossessedBy(AController* C) {      // server
       Super::PossessedBy(C);
       InitAbilityActor();
       GrantStartupAbilities();                   // server only
   }
   void AHero::OnRep_PlayerState() {              // owning client
       Super::OnRep_PlayerState();
       InitAbilityActor();                        // InitAbilityActorInfo(PlayerState, this)
   }
   ```

3. **Raise the PlayerState's net update frequency.** Its default is very low, which looks like laggy health bars rather than a bug.
4. **Declare attributes** with `ATTRIBUTE_ACCESSORS`, replicate them with `COND_None, REPNOTIFY_Always`, and call `GAMEPLAYATTRIBUTE_REPNOTIFY` in each `OnRep`. Without `REPNOTIFY_Always`, a correctly predicted value never reconciles with the prediction system.
5. **Clamp in two places**: `PreAttributeChange` for the current value and `PostGameplayEffectExecute` for the base value. Clamping only the first lets the base run past the maximum, so later damage seems to be ignored.
6. **Route damage through a meta attribute** (`IncomingDamage`) that is not replicated, and turn it into health loss in `PostGameplayEffectExecute`.
7. **Write abilities as `LocalPredicted`**, call `CommitAbility` before the effects of the action, and end every path with `EndAbility`.
8. **Use tags for relationships**: activation-required, activation-blocked and cancel-abilities-with-tag replace boolean checks between abilities.

## Pitfalls

- **Mixed mode needs the owner's Owner to be the Controller.** That is automatic for `PlayerState`; for a component on a Character you must call `SetOwner`.
- **Not everything predicts.** Execution calculations, periodic effects and effect *removal* are server-only. Do not promise instant damage numbers from an execution calculation.
- **Execution calculations bypass `PreAttributeChange`** when they capture attributes, so clamp again inside.
- **`InitGlobalData()`** had to be called manually up to UE 5.2 for target data; from 5.3 the engine does it. The missing call shows up as a client disconnect.
- **Non-instanced abilities are deprecated since 5.5.** Use instanced-per-actor; per-execution instances do not replicate.
- **An ability that never ends** blocks its own reactivation, and the failure is silent unless ability-system logging is verbose.
- **Input bound before `PlayerState` arrives.** Attempt the binding in both `SetupPlayerInputComponent` and `OnRep_PlayerState`.

## Verify

- `showdebug abilitysystem` on client and server lists the same granted abilities, tags and attribute values.
- With 150 ms simulated latency, activation starts its montage at once, and a server rejection rolls the cost back.
- Spam the button at the edge of the cooldown; no double spend occurs.
- Die, respawn and travel: abilities are neither lost nor granted twice.
- Apply overlapping buffs, remove them in a different order, and check the attribute returns to its exact base.

## References

- [Understanding the Gameplay Ability System](https://dev.epicgames.com/documentation/en-us/unreal-engine/understanding-the-unreal-engine-gameplay-ability-system)
- [Ability System Component and attributes](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-ability-system-component-and-gameplay-attributes-in-unreal-engine)
- [GASDocumentation community reference](https://github.com/tranek/GASDocumentation)
