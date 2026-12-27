---
name: structure-vue-composables-and-pinia
description: Decide what belongs in a Vue 3 composable, a Pinia store or a component, and write each so reactivity, cleanup and server rendering survive. Use when destructured state stops updating, a composable leaks listeners, "getActivePinia() was called but there was no active Pinia" is thrown, state bleeds between SSR users, or stores have become a dumping ground for API data.
license: MIT
metadata:
  subcategory: frameworks
  technologies: vue, pinia, typescript
  stage: design
  level: mid
  environment: browser
  tools: vue devtools, vitest
  outputs: composables, stores, reactivity and isolation tests
  related: migrate-vue-2-to-vue-3, configure-nuxt-rendering-and-data, manage-server-state-with-query-caches, find-browser-memory-leaks
  version: '1.0'
  provenance: original
---

# Structure Vue composables and Pinia stores

End state: stores hold only client-owned state shared across routes, composables own reusable behaviour with their own cleanup, and components stay thin.

## Decisions

| Situation | Use |
|---|---|
| Logic reused, each caller needs its own copy | Composable creating refs inside the function |
| State shared by distant components, client only | Pinia store |
| State shared by one subtree | `provide`/`inject` with a typed key |
| Data owned by the server | Query cache, or `useFetch` in Nuxt |
| Module-scope `ref` as a shared singleton | Only in apps that never render on a server |

## Workflow

1. **Accept `MaybeRefOrGetter` arguments** and call `toValue()` inside the effect, not above it. Resolving early freezes the first value.

   ```ts
   export function useUser(id: MaybeRefOrGetter<string>) {
     const user = shallowRef<User | null>(null);
     const error = shallowRef<unknown>(null);
     watchEffect(async (onCleanup) => {
       const ctrl = new AbortController();
       onCleanup(() => ctrl.abort());
       try {
         const res = await fetch(`/api/users/${toValue(id)}`, { signal: ctrl.signal });
         user.value = await res.json();
       } catch (e) {
         if (!ctrl.signal.aborted) error.value = e;
       }
     });
     return { user, error };
   }
   ```

2. **Return a plain object of refs**, so callers can destructure. Returning `reactive({...})` breaks on destructuring.
3. **Call composables synchronously in setup.** `<script setup>` restores the instance after a top-level `await`, but an ordinary async function does not, so lifecycle hooks registered later are dropped with a warning.
4. **Write stores as setup stores** when they use watchers or other composables, option stores when a free `$reset()` matters.
5. **Read stores with `storeToRefs(store)`** for state and getters; destructure actions directly.
6. **In actions, call every `useOtherStore()` before the first `await`.** Under SSR, the active Pinia may belong to a different request afterwards.

## Pitfalls

- **Dependencies after an `await` are untracked** in `watchEffect`. Read them first or use `watch` with explicit sources.
- **A setup store must return all of its state.** A private ref left out of the return breaks SSR hydration, devtools and persistence plugins.
- **`$reset()` throws on setup stores**; define your own.
- **Two stores reading each other's state during setup** recurse. Move those reads into computed values or actions.
- **`ref` proxies deeply.** Large API payloads, chart instances and map objects belong in `shallowRef` or `markRaw`; class instances with private fields fail through a proxy.
- **Destructured props are reactive only from Vue 3.5**, and `watch(count, ...)` on one still needs a getter: `watch(() => count, ...)`.
- **Pinia 4 is ESM only and expects `@vue/devtools-api` installed beside it.** CommonJS test setups fail at import.
- **Calling a store at module top level** runs before `app.use(pinia)`; router guards should call it inside the guard.

## Verify

- Mount a component using the composable, change its input ref, and assert the DOM text, not only the returned ref.
- Unmount it and check that `removeEventListener`, `abort` and interval clearing ran.
- Render two SSR requests concurrently with different users and compare the serialised Pinia state in each HTML response.
- In the browser, mutate the store from Vue DevTools and watch every consumer repaint.

## References

- [Vue composables guide](https://vuejs.org/guide/reusability/composables.html)
- [Pinia: defining a store](https://pinia.vuejs.org/core-concepts/)
- [Pinia: composing stores](https://pinia.vuejs.org/cookbook/composing-stores.html)
- [Reactive props destructure](https://vuejs.org/guide/components/props.html#reactive-props-destructure)
