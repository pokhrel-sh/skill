---
name: automate-game-playtesting
description: Run bots, scripted routes and soak tests on real game builds in CI to catch crashes, softlocks, broken levels and performance regressions. Use when each release breaks an old level, testers only cover the first hour, softlocks reach players, builds pass unit tests yet do not start, or nobody notices a slow memory leak. Not for tuning numbers from results; see balance-games-with-simulation-and-telemetry.
license: MIT
metadata:
  subcategory: production
  technologies: unity, unreal engine, godot, any
  stage: test
  level: senior
  environment: ci with gpu runners
  tools: gauntlet, unity test framework, ci
  outputs: smoke test, bot player, soak job, failure artefacts
  related: balance-games-with-simulation-and-telemetry, run-game-build-pipelines, set-game-frame-and-memory-budgets, fix-flaky-tests, test-renderers-with-image-diffs
  version: '1.0'
  provenance: original
---

# Automate game playtesting

End state: every build is started, played and shut down without a human, each failure comes with a replayable input log and a video, and people spend their test time on fun rather than on crashes.

## What to automate first

1. **Boot test**: packaged build starts, reaches the menu, loads one level, runs for 60 seconds, exits cleanly. It catches more than any later step.
2. **Level sweep**: load every map, run ten seconds, look for errors and missing assets.
3. **Critical path**: a scripted run through the main quest using debug teleports and god mode.
4. **Roaming bot**: random or goal-seeking play overnight.
5. **Soak**: 8 hours or more, watching memory and frame time.

## Workflow

1. **Add an automation interface to the game**, compiled out of the shipping configuration: load map, teleport, press an *action* (not a key), query state, set the seed, advance faster than real time.
2. **Drive intent from game state.** Bots read the objective, navmesh and enemy list. Clicking on pixels breaks whenever the UI moves; retain a few such tests for the menus only.
3. **Detect trouble in the running game:**
   - crash, assert or error-level log line;
   - stuck: less than 1 m of movement in 30 s while a goal is active;
   - out of bounds: below the kill plane, or off the navmesh for 5 s;
   - softlock: no objective reachable, no menu open and no progress for N minutes;
   - frame over 100 ms, or memory rising across identical loops.
4. **Record everything needed to repeat it**: build ID, seed, inputs by tick, last 30 seconds of video, log and save file.
5. **Triage by signature.** Group by call stack or by map and grid cell, or one bad doorway produces 300 tickets by morning.

## Running it

```bash
# Unreal: packaged client through Gauntlet
RunUAT.bat RunUnreal -project="$PROJECT" -platform=Win64 -configuration=Development \
  -build="$PACKAGED_BUILD" -test=UE.TargetAutomation -runtest="$TEST_NAME"

# Unity: play mode tests. Do not add -quit, which ends the editor before the tests finish.
"$UNITY" -batchmode -projectPath "$PROJECT" -runTests -testPlatform PlayMode -testResults results.xml
```

## Pitfalls

- **Headless only.** Without a GPU, rendering faults, shader errors and all visual problems go unseen. Run logic headless on many machines, and at least one nightly job with a real display and screenshots.
- **God mode in every test** hides that a boss can no longer be beaten. Let one bot play fairly with generous limits.
- **Accelerated time changes behaviour** if any system uses real time. First compare the state hash at 1x and 10x.
- **Bots walk where designers thought of.** Random jumping, sprinting into corners and dropping items finds the holes; give one bot bad manners.
- **Passing because nothing ran.** Assert a minimum: distance walked, enemies met, quests completed. An empty map is otherwise a green build.
- **Retry until green** conceals real races. Keep the first failure and its artefacts.

## Verify

- Plant five faults: a missing collider, a null reference in a late level, a key that never spawns, a leak of 1 MB per load, and a black screen. The suite reports all five with usable evidence.
- Replay a recorded failure on another machine and obtain the same result.
- Watch one bot session per week as video. You will see oddities that no assertion covers.
- Track how many player-reported bugs a bot could have caught, and extend from that list.

## References

- [Running Gauntlet tests in Unreal](https://dev.epicgames.com/documentation/en-us/unreal-engine/running-gauntlet-tests-in-unreal-engine)
- [Unity Test Framework command line](https://docs.unity3d.com/Packages/com.unity.test-framework@1.4/manual/reference-command-line.html)
- [Unity editor command-line arguments](https://docs.unity.com/en-us/engine/6000.0/manual/unity-editor/command-line-arguments/editor)
