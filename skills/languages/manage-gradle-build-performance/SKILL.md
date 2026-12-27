---
name: manage-gradle-build-performance
description: Speed up Gradle builds by measuring configuration, cache misses and task work, then enabling the caches safely. Use when gradlew spends a long time in "Configuring projects", tasks rerun although nothing changed, the configuration cache reports problems, several daemons eat memory, or CI never gets FROM-CACHE. Not for Maven; see manage-maven-dependency-convergence.
license: MIT
metadata:
  subcategory: jvm
  technologies: gradle, kotlin, java, android
  stage: optimize
  level: mid
  environment: any
  tools: gradle, gradle-profiler
  outputs: build profile, gradle.properties settings, fixed cache misses, timings
  related: reduce-incremental-build-times, configure-remote-build-caching, speed-up-ci-pipelines, manage-maven-dependency-convergence
  version: '1.0'
  provenance: original
---

# Manage Gradle build performance

End state: a no-change build finishes with all tasks up to date and the configuration cache reused, and CI misses are explained.

## Workflow

1. **Split the time.** Run three probes on a warm daemon:

   ```bash
   ./gradlew help                       # configuration only
   ./gradlew assemble && ./gradlew assemble   # second run shows false reruns
   ./gradlew assemble --profile         # local HTML report
   ```

   A slow `help` means configuration is the problem. Executed tasks in the second `assemble` mean broken inputs. `--scan` gives more detail, but uploads build data to an external service, so ask first.
2. **Set the defaults that are off.** All three are disabled out of the box in Gradle 9 as well:

   ```properties
   org.gradle.caching=true
   org.gradle.parallel=true
   org.gradle.configuration-cache=true
   org.gradle.jvmargs=-Xmx4g -XX:MaxMetaspaceSize=1g
   ```

   The daemon heap defaults to 512 MB, which a multi-module Kotlin build exceeds; the sign is high GC time in the profile.
3. **Work through configuration cache problems.** The run links an HTML report under `build/reports/configuration-cache/`. Typical causes are `Task.project` used inside `doLast`, build listeners, and reading files or environment variables without `providers`. Upgrade third-party plugins before patching around them. The proof is the line "Configuration cache entry reused."
4. **Find what invalidates a task**: `./gradlew :mod:compileJava --info` prints the changed input. For the build cache, add `-Dorg.gradle.caching.debug=true` on two machines and compare the hashes per input.
5. **Reduce work per change.** Use `implementation` in place of `api` so consumers skip recompilation after internal edits, replace `kapt` with KSP where the processor supports it, and register tasks lazily with `tasks.register`.
6. **Tune tests separately**: `maxParallelForks` defaults to 1 per task. Raise it only if tests do not share ports, files or databases.

## Pitfalls

- **Timestamps, git hashes and build numbers in generated sources or manifests** change every build and invalidate everything downstream. Add them only in release packaging.
- **Absolute paths as inputs** prevent hits between machines. Declare `@PathSensitive(PathSensitivity.RELATIVE)`.
- **`org.gradle.configuration-cache.problems=warn` left in place** hides real violations; stale values then get reused. Limit it to the migration, with an end date.
- **Different JVM arguments start additional daemons.** An IDE and a terminal with separate JDKs keep two alive; `gradle --status` lists those of the same version, and a toolchain-pinned daemon JVM avoids it.
- **Snapshot and dynamic versions** are cached for 24 hours. This gives "works on CI, not here" and slow resolution checks. Prefer fixed versions with lock files.
- **`clean` in scripts** discards incremental state. If a build needs it to be right, an undeclared input exists; fix that.
- **Developers pushing to a shared remote cache** can publish results from odd environments. Let only CI push.

## Verify

- Run `gradle-profiler --benchmark` with an ABI-changing and a non-ABI-changing scenario. Report median and spread before and after.
- Two consecutive `./gradlew build` runs show no executed tasks other than intentionally untracked ones.
- On a clean checkout with a different path, compile tasks report `FROM-CACHE`.
- Build a release artifact with `--no-build-cache --rerun-tasks` and compare its contents with the cached one.

## References

- [Gradle performance guide](https://docs.gradle.org/current/userguide/performance.html)
- [Configuration cache](https://docs.gradle.org/current/userguide/configuration_cache.html)
- [Debugging build cache misses](https://docs.gradle.org/current/userguide/build_cache_debugging.html)
