---
name: handle-react-suspense-and-error-boundaries
description: Place Suspense and error boundaries so slow or failing regions degrade alone, retries work, and visible content does not flash back to a spinner. Use when the whole page goes blank on one error, a fallback reappears on every filter change, "A component was suspended by an uncached promise" is logged, lazy chunks fail after a deploy, or an error boundary misses an exception.
license: MIT
metadata:
  subcategory: react
  technologies: react
  stage: implement
  level: mid
  environment: browser
  tools: react devtools, browser network panel
  outputs: boundary map, reset wiring, error reporting hooks
  related: structure-react-server-components, stream-server-rendered-html, design-loading-and-skeleton-states, manage-server-state-with-query-caches, debug-production-javascript-with-source-maps
  version: '1.0'
  provenance: original
---

# Handle React Suspense and error boundaries

End state: each independently useful region has its own loading and failure state, retry actually refetches, and updates to visible content never regress to a skeleton.

## Workflow

1. **Draw the boundaries from the design, not the component tree.** Things that make sense only together share one Suspense boundary; anything still useful without its neighbour gets its own.
2. **Wrap error outside Suspense** for each region, so a rejected promise lands in the nearby boundary:

   ```tsx
   <ErrorBoundary FallbackComponent={PanelError} resetKeys={[accountId]} onReset={reset}>
     <Suspense fallback={<PanelSkeleton />}>
       <Invoices accountId={accountId} />
     </Suspense>
   </ErrorBoundary>
   ```

   This uses `react-error-boundary`; the built-in route is a class with `getDerivedStateFromError`.
3. **Clear the failed data on reset.** Re-rendering alone reads the same cached rejection. With TanStack Query pass `reset` from `useQueryErrorResetBoundary`; with your own cache, evict the key.
4. **Mark updates as transitions.** `startTransition` or `useDeferredValue` keeps old content on screen while new data loads; show `isPending` as a subtle dim. Use a `key` when the subject really changes (a different customer) and a fallback is the honest thing to show.
5. **Report once at the root.** `createRoot(el, { onCaughtError, onUncaughtError, onRecoverableError })` (React 19) covers boundaries nobody instrumented.
6. **Handle dead chunks.** `React.lazy` caches a rejected import, so retry inside the same page load fails forever. Catch the import error, reload once guarded by `sessionStorage`, and keep the previous deployment's assets available.

## What boundaries do not catch

| Thrown in | Caught by an error boundary? |
|---|---|
| Render, lifecycle, `use()`, effects | Yes |
| The function passed to `startTransition` | Yes, since React 19 |
| Event handler, `setTimeout`, plain promise | No; set error state yourself or call `showBoundary` |
| The boundary's own fallback | No; the next one up gets it |
| Server render | Suspense emits the fallback and the client retries |

## Pitfalls

- **Suspense ignores `useEffect` fetches.** Only `lazy`, `use`, and Suspense-aware data sources trigger it.
- **`use(fetch(...))` in render suspends forever**, because each attempt makes a new promise. Create it in a server component, an event, or a cache.
- **React may hold back a nested fallback reveal by about 300 ms** to avoid jitter. Tests that expect an instant swap are flaky by design; await the final content.
- **A skeleton of a different height** moves the page when content arrives. Reserve the real dimensions.
- **Sibling components that both suspend** in one boundary can still waterfall when fetching starts in render. Preload at the route.

## Verify

- Block one API URL in DevTools request blocking. Only that region shows an error, navigation still works, and unblocking then clicking Retry issues a new request.
- Under Slow 4G, change the filter five times: earlier results stay visible and no skeleton returns.
- Throw from a click handler and confirm your reporter received it even though the UI did not change.
- Delete a lazy chunk from the server and navigate: one reload, then a readable message, never a reload loop.

## References

- [Suspense](https://react.dev/reference/react/Suspense)
- [createRoot error options](https://react.dev/reference/react-dom/client/createRoot#parameters)
- [react-error-boundary](https://github.com/bvaughn/react-error-boundary)
