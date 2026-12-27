---
name: build-jetbrains-plugins
description: Build and publish IntelliJ Platform plugins with the 2.x Gradle plugin, correct threading, and verified compatibility across IDE versions. Use when the IDE freezes or logs "Slow operations are prohibited on EDT", when a plugin breaks on a new IDE release, when Java 21 versus 25 bytecode errors appear, or when Marketplace rejects since-build or until-build.
license: MIT
metadata:
  subcategory: editors
  technologies: kotlin, java, gradle, intellij platform
  stage: implement
  level: senior
  environment: jetbrains ide
  tools: gradle, plugin verifier
  outputs: signed plugin zip, compatibility report, light platform tests
  related: build-vscode-extensions, build-language-server, manage-gradle-build-performance, structure-kotlin-coroutines-and-flows
  version: '1.0'
  provenance: original
---

# Build JetBrains plugins

End state: a plugin that keeps the UI thread free, loads without a restart, and is verified against every IDE build it claims to support.

## Workflow

1. **Set the target from the lowest IDE you support**, not the newest. Compiling against the oldest version is what stops you from calling newer APIs, and it fixes the Java level:

   | Platform | Branch | Java |
   |---|---|---|
   | 2024.2 to 2026.1 | 242 to 261 | 21 |
   | 2026.2 and later | 262 and up | 25 |

   A leftover explicit toolchain of 21 against 2026.2 fails with class file version errors.
2. **Use `org.jetbrains.intellij.platform`**, the 2.x Gradle plugin. The older `org.jetbrains.intellij` cannot target 2024.2 or later. Current 2.x releases need Gradle 9. From 2025.3 IntelliJ IDEA and PyCharm are single products, so the dependency is `intellijIdea(VERSION)`; the Community and Ultimate helpers are for earlier versions.
3. **Depend on the least you can.** `com.intellij.modules.platform` alone loads in every IDE. Java PSI needs `com.intellij.java`; put it behind an optional dependency with its own config file, or the plugin disappears from PyCharm and WebStorm.
4. **Register in `plugin.xml`** through extension points and light services. Avoid application components, which also block dynamic loading.
5. **Move work off the EDT.** Read PSI and VFS inside a read action. In Kotlin on 2024.1 or later, launch from a service-injected `CoroutineScope` and use the suspending `readAction { }`, which yields to pending writes. Do the write in a short write action or `WriteCommandAction`, so undo works.
6. **Implement `getActionUpdateThread()`** and return `BGT` if `update()` reads PSI or files. `update()` runs constantly, so keep it to cheap checks.
7. **Sign and publish** with `signPlugin` and `publishPlugin`. The first upload of a new plugin goes through the Marketplace site by hand. Use a separate channel such as `eap` for previews.

## Decisions

- **`until-build`**: leaving it out claims every future version. That spares you an empty release per IDE version, but a break reaches users first. Set it when you use internal or experimental API. Values must be real branches: `999.*` is rejected.
- **One artefact or one per platform line?** Keep one until an incompatible API forces a split; the IDE then picks the compatible build for each user.

## Pitfalls

- **Catching `Exception` swallows `ProcessCanceledException`**, and the IDE stalls waiting for a cancelled task. Rethrow it, and call `ProgressManager.checkCanceled()` in loops.
- **PSI held across read actions goes stale.** Keep a `SmartPsiElementPointer` and check validity again. Static caches of PSI, `Project` or `Language` also leak and prevent unloading.
- **Null results during indexing.** Index lookups throw `IndexNotReadyException` in dumb mode. Mark features that do not need indexes as `DumbAware`, and defer the others with `DumbService`.
- **Bundling the Kotlin standard library or coroutines** clashes with the IDE's copies. Set `kotlin.stdlib.default.dependency=false`, and never package coroutines.
- **`invokeLater` without a modality state** may run after a dialog changed the model. Use `Application.invokeLater` and recheck your data.

## Verify

- `./gradlew verifyPlugin` against the lowest, current and EAP builds. Treat internal-API and scheduled-for-removal findings as work items.
- `./gradlew runIde`, then type in a large file while the feature runs. Freezes write thread dumps to the IDE log folder.
- Install the built ZIP in a stock IDE, disable it, and enable it again. No restart prompt should appear.
- Run fixture tests (`BasePlatformTestCase`) on the oldest and newest platform.

## References

- [Build number ranges and Java versions](https://plugins.jetbrains.com/docs/intellij/build-number-ranges.html)
- [Threading model](https://plugins.jetbrains.com/docs/intellij/threading-model.html)
- [IntelliJ Platform Gradle Plugin 2.x](https://plugins.jetbrains.com/docs/intellij/tools-intellij-platform-gradle-plugin.html)
- [Dynamic plugins](https://plugins.jetbrains.com/docs/intellij/dynamic-plugins.html)
