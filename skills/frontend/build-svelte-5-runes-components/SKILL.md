---
name: build-svelte-5-runes-components
description: Write or convert Svelte components with runes ($state, $derived, $effect, $props, snippets) without losing reactivity or creating effect loops. Use when a Svelte 4 component needs migrating, an update to an object or class does not render, effect_update_depth_exceeded or ownership_invalid_mutation appears, or exported state from a .svelte.js file fails to compile.
license: MIT
metadata:
  subcategory: frameworks
  technologies: svelte, sveltekit, typescript
  stage: implement
  level: mid
  environment: browser
  tools: sv cli, svelte-check, vitest
  outputs: runes components, shared state modules, migration notes
  related: choose-browser-storage, debug-hydration-mismatches, structure-vue-composables-and-pinia, implement-optimistic-updates-with-rollback
  version: '1.0'
  provenance: original
---

# Build Svelte 5 runes components

End state: state flows down through props, changes flow up through callbacks, values are derived rather than synchronised, and effects touch only the outside world.

## Workflow

1. **Check versions**: `npm ls svelte @sveltejs/kit`. Reassignable `$derived` needs 5.25, `await` in components needs 5.36 plus `experimental.async`.
2. **Migrate mechanically, then by hand.** `npx sv migrate svelte-5` converts syntax, but leaves `createEventDispatcher` and turns ambiguous `$:` blocks into `run(...)` from `svelte/legacy`. Treat every `run` as a review comment: value becomes `$derived`, side effect becomes `$effect`.
3. **Declare state by how it changes**:

   | Data | Rune |
   |---|---|
   | Primitive, small object or array you mutate | `$state` |
   | Large API result replaced wholesale | `$state.raw` |
   | Anything computable | `$derived`, or `$derived.by` for a block |
   | `Map`, `Set`, `Date`, `URL` | Reactive classes from `svelte/reactivity` |

4. **Optimistic values without an effect**: assign to a `$derived`; it snaps back when its source changes.

   ```svelte
   <script>
     let { likes, onlike } = $props();
     let shown = $derived(likes);
     async function like() {
       shown += 1;
       try { await onlike(); } catch { shown = likes; }
     }
   </script>
   <button onclick={like}>{shown}</button>
   ```

5. **Share state from `.svelte.js` or `.svelte.ts`** by exporting an object you mutate, or getter functions. `export let count = $state(0)` cannot be exported once it is reassigned.
6. **Replace slots with snippets** and `on:click` with `onclick`. Event modifiers no longer exist, so call `event.preventDefault()` yourself.

## Pitfalls

- **Destructuring `$state` takes a snapshot.** `let { done } = todo` never updates; `$props()` and `$derived` destructuring do stay reactive.
- **Class instances are not proxied.** Put `$state` on the class fields. Those fields become prototype accessors, so spreading or `JSON.stringify` misses them.
- **Pass arrow functions for methods**: `onclick={todo.reset}` loses `this`.
- **Effects track only synchronous reads.** Anything read after `await` or inside `setTimeout` is invisible.
- **An effect that reads and writes the same state** loops. Derive it, or wrap the read in `untrack`.
- **`$effect` never runs on the server**, so it cannot prepare SSR output.
- **Mutating a prop** does nothing for a plain object and warns for a proxy. Use a callback or `$bindable`.
- **Module-level state on the server is shared by all visitors.** In SvelteKit keep per-user data in `event.locals`, load functions or context.
- **Hand proxies to libraries through `$state.snapshot`**; `structuredClone` rejects them.
- **SvelteKit 3 removed `$app/stores`**; read `page` from `$app/state`.

## Verify

- `npx svelte-check` is clean and the dev console shows no `ownership_` or `state_` warnings during a full interaction pass.
- Click, type, reorder and delete in the browser. Test with nested edits, because shallow examples hide proxy mistakes.
- Put `$inspect(value)` beside a suspicious value and confirm it logs once per change.
- With JavaScript disabled, the server HTML still contains the initial state.

## References

- [$state](https://svelte.dev/docs/svelte/$state)
- [$derived](https://svelte.dev/docs/svelte/$derived)
- [$effect](https://svelte.dev/docs/svelte/$effect)
- [Svelte 5 migration guide](https://svelte.dev/docs/svelte/v5-migration-guide)
