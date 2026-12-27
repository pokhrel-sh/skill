---
name: structure-unreal-gameplay-framework
description: Place Unreal gameplay code in the right framework class (GameMode, GameState, PlayerController, PlayerState, Pawn, subsystem) by lifetime and network visibility. Use when GetGameMode returns null on clients, score or inventory vanishes on respawn or map travel, BeginPlay reads a null PlayerState, or a character class has grown into a god object. Not for replication mechanics; see replicate-unreal-actors.
license: MIT
metadata:
  subcategory: unreal
  technologies: unreal engine, cpp, blueprint
  stage: design
  level: mid
  environment: unreal editor
  tools: unreal editor
  outputs: class responsibility map, refactored framework classes
  related: replicate-unreal-actors, balance-unreal-blueprints-and-cpp, build-unreal-gameplay-ability-system, architect-game-state-and-scenes
  version: '1.0'
  provenance: original
---

# Structure the Unreal gameplay framework

End state: each piece of state lives in the class whose lifetime and visibility match it, so respawn, travel and joining clients need no special cases.

## Decisions

| State or rule | Class | Exists on | Survives respawn | Survives map change |
|---|---|---|---|---|
| Win conditions, spawning, login | `AGameModeBase` | Server only | yes | no |
| Match clock, team scores | `AGameStateBase` | Everyone | yes | no |
| Name, score, team, ability system for heroes | `APlayerState` | Everyone | yes | copied on seamless travel |
| Input mapping, HUD, camera, UI requests | `APlayerController` | Server and owning client | yes | seamless only |
| Health, movement, mesh | `APawn` or `ACharacter` | Everyone relevant | no | no |
| Save slots, online session, settings | `UGameInstanceSubsystem` | Each process, not replicated | yes | yes |
| Per-level managers | `UWorldSubsystem` | Each world | yes | no |

Classify by asking, in order: who may change it, who must see it, and when it should be forgotten.

## Workflow

1. **List the state** in your largest Character or GameMode and mark each item with the three answers above. Most items will not belong there.
2. **Move identity out of the Pawn first.** Score, loadout and team on a Pawn are lost on death; `PlayerState` is the home for them.
3. **Replace singletons and "manager" actors** with subsystems. They are created and destroyed by the engine, need no placement in a level, and are callable from Blueprint.
4. **Extract Pawn features into `UActorComponent`s** along lines that other pawns could reuse.
5. **Pair base classes correctly.** `AGameModeBase` goes with `AGameStateBase`, and `AGameMode` with `AGameState`. Mixing them breaks match-state handling.
6. **Carry data across travel.** Enable `bUseSeamlessTravel`, set a transition map, and override `APlayerState::CopyProperties`. Override `OverrideWith` for a returning disconnected player.
7. **Set the GameMode per map or by prefix** in Project Settings, and put no rules in the Level Blueprint, which cannot be reused or unit tested.

## Pitfalls

- **Client `BeginPlay` runs before its friends arrive.** `PlayerState`, `GameState` and the Controller replicate independently. React in `OnRep_PlayerState` and check for null; a `Delay` node only hides the race on a fast connection.
- **`PossessedBy` is server-only.** Client-side setup that depends on possession belongs in `OnRep_PlayerState` or the controller-changed notification.
- **Constructors run for the class default object.** Spawning, `GetWorld()` or reading config there crashes the editor at startup. Create default subobjects only.
- **A `UObject*` member without `UPROPERTY()`** is invisible to garbage collection and dangles about a minute later, far from the cause.
- **`GetPlayerController(0)`** is the local player on a client and an arbitrary connected player on a dedicated server.
- **Seamless travel behaves differently in Play In Editor.** Test travel in standalone processes started with `-game`.
- **GameInstance as a dumping ground.** Data there is per process and never replicated, so clients and server silently disagree.

## Verify

- Play with two clients and a dedicated server; each client reads the match clock and both scores without touching the GameMode.
- Kill and respawn a player: score, team and loadout persist, while health and position reset.
- Travel to a second map and confirm the values that should survive do, then return to the menu and confirm they do not.
- Join in the middle of a match and compare HUD contents with an existing client.

## References

- [Gameplay framework](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-framework-in-unreal-engine)
- [Game Mode and Game State](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine)
- [Programming subsystems](https://dev.epicgames.com/documentation/en-us/unreal-engine/programming-subsystems-in-unreal-engine)
- [Travelling in multiplayer](https://dev.epicgames.com/documentation/en-us/unreal-engine/travelling-in-multiplayer-in-unreal-engine)
