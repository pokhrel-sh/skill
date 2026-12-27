---
name: migrate-vue-2-to-vue-3
description: Upgrade a Vue 2 application to Vue 3 in shippable steps with Vue 2.7, @vue/compat and per-component flags. Use when an app is stuck on end-of-life Vue 2, a component library blocks the upgrade, v-model or listeners silently stop working, transitions or filters break after the bump, or compat deprecation warnings flood the console.
license: MIT
metadata:
  subcategory: frameworks
  technologies: vue, vue-compat, vite, pinia
  stage: migrate
  level: senior
  environment: browser
  tools: vue-compat, eslint-plugin-vue, playwright
  outputs: dependency audit, compat burn-down, migrated app
  related: structure-vue-composables-and-pinia, configure-nuxt-rendering-and-data, test-visual-regressions, write-stable-playwright-tests
  version: '1.0'
  provenance: original
---

# Migrate Vue 2 to Vue 3

End state: the app runs on plain `vue@3` with no compat alias, and each step along the way was releasable.

## Discover

- Vue 2 reached end of life on 31 December 2023, so security fixes require a commercial vendor or this migration.
- For every dependency with a Vue peer range, find its Vue 3 version. UI kits decide the schedule: anything touching private VNode internals cannot run under the compat build, and an old Vuetify or Element UI must be replaced or upgraded at the same time as the core.
- Count uses of the constructs with no automatic path: filters, `$on`/`$once`/`$off` event buses, `Vue.extend`, render functions, `functional: true` templates.

## Workflow

1. **Go to Vue 2.7 first.** It has `<script setup>` and the Composition API, so new code can already be Vue 3 shaped. Replace mixins and Vuex modules opportunistically (Pinia 2 supports Vue 2; 3 and later do not).
2. **Change the toolchain** while still on 2.7, normally to Vite, and release it.
3. **Build the safety net**: Playwright flows and screenshots of key pages. Unit tests must be rewritten for Test Utils 2 anyway and cannot prove parity.
4. **Swap in compat.** Install matching versions of `vue` and `@vue/compat`, alias `vue` to `@vue/compat`, and set `compilerOptions.compatConfig.MODE` to 2.
5. **Burn down by flag, not by file.** Warnings carry ids such as `COMPONENT_V_MODEL`. Fix one id everywhere, then disable it with `configureCompat({ COMPONENT_V_MODEL: false })` so it cannot return.
6. **Flip components to `compatConfig: { MODE: 3 }`** as they come clean, starting with leaves.
7. **Remove the alias.** Do not stay on compat: it exists as a bridge and may be dropped in a future minor.

## Pitfalls

Most breaking changes warn. These fail silently or look like something else:

- **Component `v-model`** uses `modelValue` and `update:modelValue` rather than `value` and `input`. The field renders and simply never updates.
- **`.native` is gone and `$listeners` merged into `$attrs`.** A component that emits `click` without declaring it in `emits` fires the parent's handler twice, once from the native event.
- **`v-if` now beats `v-for`** on the same element, so the loop variable is undefined in the condition.
- **`watch` on an array** no longer triggers on `push` without `deep: true`.
- **Transition classes** became `v-enter-from` and `v-leave-from`; the old names leave an unanimated jump.
- **`beforeDestroy` and `destroyed`** never run under their old names outside compat, which turns cleanup into leaks.
- **`false` stays on ordinary attributes** as `attr="false"`; only `null` or `undefined` remove them.
- **Scoped `>>>` and `/deep/`** must be `:deep()`.

## Verify

- Console in compat mode shows zero deprecation ids on a full click-through, not only on the home page.
- Exercise every custom input: type, clear, submit, reset.
- Compare screenshots with transitions both running and settled.
- Navigate between heavy routes twenty times and check heap size, since missed unmount hooks show up here.

## Rollback

Until the alias is removed, reverting is a dependency change per release. Keep the 2.7 branch deployable until compat has been in production for one full cycle.

## References

- [Vue 3 migration guide](https://v3-migration.vuejs.org/)
- [Migration build](https://v3-migration.vuejs.org/migration-build.html)
- [Breaking changes list](https://v3-migration.vuejs.org/breaking-changes/)
