---
name: fix-react-effect-misuse
description: Replace useEffect code that derives state, chains updates, races requests or leaks listeners with render-time computation, event handlers, keys, useSyncExternalStore or useEffectEvent. Use when an effect loops, "Maximum update depth exceeded" appears, a fetch shows the previous item's data, an effect fires twice in development, or the set-state-in-effect lint fails after an upgrade.
license: MIT
metadata:
  subcategory: react
  technologies: react
  stage: debug
  level: mid
  environment: browser
  tools: eslint, react devtools, browser network panel
  outputs: corrected components, race regression test
  related: eliminate-unnecessary-react-renders, choose-react-state-management, manage-server-state-with-query-caches, find-browser-memory-leaks
  version: '1.0'
  provenance: original
---

# Fix React effect misuse

End state: every remaining effect synchronises with something outside React and undoes itself on cleanup; everything else runs in render or in an event handler.

## Discover

Run the lint first. `eslint-plugin-react-hooks` v7 (pulled in by `eslint-config-next` 16) turns on `set-state-in-effect`, `refs` and `purity` as errors, so code that passed on v5 now fails unchanged. List the hits, then classify each effect by what it touches.

## Decisions

| The effect does this | Replace with |
|---|---|
| Computes state from props or state | A plain expression in render; `useMemo` only if measured slow |
| Resets state when an id changes | `key={id}` on the component |
| Reacts to a click or submit through a flag | Call it from that event handler |
| Subscribes to a store or browser API | `useSyncExternalStore` |
| Fetches on mount or on param change | Framework loader or a query cache; otherwise add cleanup |
| Reads `localStorage` after mount to avoid mismatch | React 19.3 `use(browser())` inside `<Suspense>`, or an inline pre-paint script |
| Talks to a widget, socket or timer | Keep it, with symmetric cleanup |

## Workflow

1. **Delete derived state** before touching dependency arrays. Most loops disappear with the extra `useState`.
2. **Never silence `exhaustive-deps` to stop a loop.** The dependency is unstable because an object or function is rebuilt each render: move it inside the effect or outside the component.
3. **Extract non-reactive reads with `useEffectEvent`** (React 19.2+), so a theme change does not reconnect a chat socket. Declare it beside the effect, call it only from effects, and never list it as a dependency or pass it down.
4. **Guard every async effect** against out-of-order responses:

   ```tsx
   useEffect(() => {
     const ctrl = new AbortController();
     fetch(`/api/users/${id}`, { signal: ctrl.signal })
       .then(r => r.json())
       .then(setUser)
       .catch(e => { if (e.name !== 'AbortError') setError(e); });
     return () => ctrl.abort();
   }, [id]);
   ```

5. **Make cleanup mirror setup.** StrictMode mounts, unmounts and mounts again in development precisely to expose asymmetry.

## Pitfalls

- **A `didInit` ref that suppresses the double run hides the bug.** Real unmount and remount still happens in production: `<Activity mode="hidden">` tears effects down and re-creates them while keeping state.
- **`getSnapshot` returning a fresh object** makes `useSyncExternalStore` loop. Return a cached immutable reference.
- **App-wide initialisation** belongs at module scope or in the entry file, not in a root effect.
- **Analytics on view is a legitimate effect; analytics on purchase is not.** The second belongs to the event, or a remount reports it twice.
- **Effects run child first**, so a parent effect cannot prepare something a child effect needs.
- **An aborted request can still have mutated the server.** Abort protects the UI only.

## Verify

- Throttle to Slow 4G, click item A then B quickly. The panel shows B, and the A request is listed as cancelled.
- Mount and unmount the component ten times; `getEventListeners(window)` in the Chrome console returns the same counts as before.
- With StrictMode on, connect logs alternate connect, disconnect, connect and end with one live connection.
- Render once in the Profiler after a prop change: one commit, not a commit followed by a corrective commit.

## References

- [You Might Not Need an Effect](https://react.dev/learn/you-might-not-need-an-effect)
- [useEffectEvent](https://react.dev/reference/react/useEffectEvent)
- [set-state-in-effect lint](https://react.dev/reference/eslint-plugin-react-hooks/lints/set-state-in-effect)
- [react-dom browser API](https://react.dev/reference/react-dom/browser)
