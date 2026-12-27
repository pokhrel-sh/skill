---
name: migrate-angular-to-signals-and-standalone
description: Move an Angular codebase from NgModules, decorators and zone.js to standalone components, signals, OnPush and zoneless change detection using the official schematics in a safe order. Use when upgrading to Angular 20 to 22, when views stop updating after removing zone.js, when provideZoneChangeDetection still appears, or when planning @Input to input() conversion.
license: MIT
metadata:
  subcategory: frameworks
  technologies: angular, typescript, rxjs
  stage: migrate
  level: senior
  environment: angular
  tools: angular cli, ng update, angular devtools
  outputs: migration sequence, converted components, zoneless build
  related: manage-rxjs-subscriptions-in-angular, eliminate-unnecessary-react-renders, resolve-dependency-version-conflicts, write-stable-playwright-tests
  version: '1.0'
  provenance: original
---

# Migrate Angular to signals and standalone

End state: standalone bootstrap, signal-based inputs and queries, no `zone.js` in the bundle, and every view still refreshing.

## Discover

- `ng version`, then `ng update` one major at a time. Skipping majors skips their automatic migrations.
- Defaults moved: standalone is the default from v19, zoneless from v21, and **v22 makes a component with no `changeDetection` setting `OnPush`**. The v22 update writes `ChangeDetectionStrategy.Eager` (the renamed old default) where needed, so those lines are your to-do list.
- `grep -rnE "provideZoneChangeDetection|NgZone|onStable|onMicrotaskEmpty|detectChanges\(" src`.

## Workflow

1. **Standalone, three passes, building and testing between each**:

   ```bash
   ng generate @angular/core:standalone --mode=convert-to-standalone
   ng generate @angular/core:standalone --mode=prune-ng-modules
   ng generate @angular/core:standalone --mode=standalone-bootstrap
   ```

   Then grep for `standalone-migration`, the marker left on references it could not remove.
2. **Control flow**: `ng generate @angular/core:control-flow`. Review each `@for` `track`; the schematic cannot know your identity field, and tracking the object recreates rows after every refetch.
3. **Inputs, queries, outputs**, by folder: `signal-input-migration`, `signal-queries-migration`, `output-migration`. Add `--insert-todos` to learn why an input was skipped, usually because the class writes to it. That one becomes `model()` or a `linkedSignal`.
4. **State**: turn fields the template reads into `signal`, derived getters into `computed`.
5. **OnPush** leaf to root, removing `Eager` as each component proves clean.
6. **Zoneless last.** On v20 add `provideZonelessChangeDetection()`; from v21 remove `provideZoneChangeDetection`. Take `zone.js` out of `polyfills` for **both** build and test targets, then uninstall it.

## Pitfalls

- **A view that updates only after a click elsewhere** is the signature of a plain field assigned in a callback. Zone.js used to hide it. Make the field a signal.
- **Mutating a signal's array in place notifies nobody.** Use `update(xs => [...xs, x])`.
- **`NgZone.onStable` never emits without zones** and `isStable` is always true, so code waiting on it hangs. Use `afterNextRender`.
- **`effect()` that sets other signals** rebuilds the tangle you are leaving; prefer `computed` or `linkedSignal`.
- **Reading `resource.value()` in the error state throws.** Guard with `hasValue()`.
- **SSR relied on zone stability.** Wrap custom async work in `PendingTasks`, or the server serialises before data arrives.
- **`--best-effort-mode` may break the build** by design. Use it only on a clean branch.
- **`--path` still analyses the whole workspace; `--analysis-dir` does not**, and references outside it are missed.

## Verify

- `fixture.whenStable()` tests without manual `detectChanges()` pass, since those calls mask missing notifications.
- In the running app, visit each screen that updates from timers, sockets, third-party callbacks and `postMessage`, and watch it refresh with the mouse still.
- `grep -l "__zone_symbol__" dist -r` finds nothing, and the initial bundle shrank.
- Angular DevTools profiler shows only affected components checked for one keystroke.

## Rollback

Each schematic is its own commit. Zoneless reverts with a provider and the polyfill entry, independently of the signal work.

## References

- [Standalone migration](https://angular.dev/reference/migrations/standalone)
- [Signal inputs migration](https://angular.dev/reference/migrations/signal-inputs)
- [Zoneless guide](https://angular.dev/guide/zoneless)
- [Angular changelog](https://github.com/angular/angular/blob/main/CHANGELOG.md)
