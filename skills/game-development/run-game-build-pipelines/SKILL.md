---
name: run-game-build-pipelines
description: Automate Unity, Unreal and Godot builds from commit to store branch, with correct failure detection, import and cook caches, versioning, symbols and SteamPipe upload. Use when CI reports success but the build is broken, builds take hours, a release cannot be reproduced, crash dumps have no symbols, or uploading to Steam is a manual job. Not for in-game tests; see automate-game-playtesting.
license: MIT
metadata:
  subcategory: production
  technologies: unity, unreal engine, godot, steam
  stage: release
  level: senior
  environment: ci
  tools: unity cli, runuat, godot cli, steamcmd
  outputs: build scripts, cached runners, symbol archive, store upload job
  related: automate-game-playtesting, reduce-game-installation-size, speed-up-ci-pipelines, symbolicate-and-triage-mobile-crashes, define-release-validation-gates
  version: '1.0'
  provenance: original
---

# Run game build pipelines

End state: any commit can be rebuilt from a clean machine, a red build is always red, testers receive a playable version the same day, and each shipped binary can be matched to its source and symbols.

## Commands

```bash
# Unity: the method must exit non-zero itself when the BuildReport is not Succeeded
"$UNITY" -batchmode -quit -projectPath "$PROJECT" -buildTarget Win64 \
  -executeMethod Build.Release -logFile -

# Unreal: compile, cook, stage, package
RunUAT.bat BuildCookRun -project="$PROJECT" -platform=Win64 -clientconfig=Shipping \
  -build -cook -stage -pak -archive -archivedirectory="$OUT" -unattended

# Godot: the preset name comes from export_presets.cfg; the target folder must exist
godot --headless --path "$PROJECT" --export-release "Windows Desktop" "$OUT/game.exe"
```

## Workflow

1. **Pin the engine version**, including the patch number, plugins and SDKs, in the repository. Fail if the runner's version differs.
2. **Detect failure explicitly.** `BuildPipeline.BuildPlayer` *returns* a report rather than throwing, so a failed Unity build can end with exit code 0. Check `report.summary.result` and call `EditorApplication.Exit(1)`. For every engine, also check that the artefact exists, is newer than the job start, and exceeds a minimum size.
3. **Cache the slow part**: Unity's `Library` folder or an Accelerator, Unreal's derived data cache shared between machines, Godot's `.godot` import data. Key them by engine version and platform.
4. **Use two lanes**: a fast incremental build for each merge, and a clean nightly one that ships. Incremental output never goes to players.
5. **Stamp the version** from CI into the binary and the main menu: version, build number, short commit.
6. **Archive symbols** for each released build (PDB, dSYM, IL2CPP and `.so` symbols) in the same job, *before* upload. They cannot be regenerated later.
7. **Boot the packaged build** on a runner with a GPU, and take a screenshot.
8. **Upload to a beta branch.** SteamPipe's `SetLive` works only for beta branches; making a build live on the default branch is done by hand in the App Admin panel. Treat that as the approval step.

## Decisions

- **Hosted or own runners?** Checkouts of hundreds of gigabytes and warm caches favour your own machines with fast SSDs. Hosted ones are fine for small projects.
- **Git LFS or Perforce?** Once artists edit many binary files at once, exclusive locks matter more than branching. LFS supports locking, but the team has to use it.

## Pitfalls

- **`-nographics` on jobs that need the GPU**, such as light baking or rendering thumbnails, silently produces missing or black results.
- **Unity in batch mode skips the API updater** unless `-accept-apiupdate` is given, so an old package compiles in the editor and not in CI.
- **Scripting defines changed by code** right before the build are not applied until the next domain reload. Set them in a build profile or a separate launch.
- **Editor-only references** that compile locally break the player build. This is why each merge has to build the player, not only run editor tests.
- **Licence seats held by dead jobs.** Return the licence in a step that always runs.
- **Steam account with full rights in CI.** Use a separate one limited to uploading builds of this app, and store its login token as a secret.
- **Debug menus, cheats and test servers in the shipping configuration.** Scan the package for their marker strings.

## Verify

- Introduce a script error, a missing shader and a full disk in turn. Each fails the pipeline with a readable reason.
- Delete all caches and rebuild an old release tag. It works, and it boots.
- Crash a shipping build deliberately, and get a readable stack from the archived symbols.
- Install from the beta branch on a PC without developer tools, and play for ten minutes: missing runtimes and redistributables only show up there.

## Rollback

Keep the last three released builds on the store ready to be set live again, and check that a downgraded client can read newer saves or refuses them without damage.

## References

- [Unity editor command-line arguments](https://docs.unity.com/en-us/engine/6000.0/manual/unity-editor/command-line-arguments/editor)
- [Unreal build operations](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-operations-cooking-packaging-deploying-and-running-projects-in-unreal-engine)
- [Godot command line tutorial](https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html)
- [Uploading to Steam](https://partner.steamgames.com/doc/sdk/uploading)
