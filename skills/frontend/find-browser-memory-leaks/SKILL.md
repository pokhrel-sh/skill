---
name: find-browser-memory-leaks
description: Prove and locate memory leaks in web pages with repeatable scenarios, heap snapshot comparison and retainer analysis. Use when a tab grows for hours, a dashboard crashes with "Aw, Snap", detached DOM nodes accumulate after route changes, or a single-page app slows the longer it stays open. For server processes see find-nodejs-memory-leaks.
license: MIT
metadata:
  subcategory: performance
  technologies: javascript, chrome-devtools
  stage: debug
  level: senior
  environment: browser
  tools: chrome devtools memory panel, memlab, puppeteer
  outputs: leak reproduction, retainer path, fix, regression check
  related: fix-react-effect-misuse, manage-rxjs-subscriptions-in-angular, find-nodejs-memory-leaks, record-performance-traces-in-devtools, profile-heap-growth
  version: '1.0'
  provenance: original
---

# Find browser memory leaks

End state: a scripted scenario that used to grow memory in proportion to repetitions is now flat, and the retaining reference has been identified by name.

## Workflow

1. **Establish that it leaks.** Choose a cycle that ends where it began, such as open and close a dialog. Repeat it 5, then 10, then 20 times, forcing garbage collection before each reading. Growth proportional to repetitions is a leak. Growth that levels off is a cache.
2. **Use a clean environment**: a production build with readable names, a profile without extensions, and the console closed and cleared.
3. **Take three snapshots**: after a warm-up cycle, after N further cycles, after N more. In snapshot 3 choose "Objects allocated between Snapshot 1 and Snapshot 2". What is still alive there survived a complete later round.
4. **Look for counts that are multiples of N** (choose an odd N such as 7). Seven `Detached <div>` trees or seven closures from one file point straight at the scenario.
5. **Read the Retainers pane from the object upwards** to the first name you recognise. Ignore entries shown in grey or at larger distance, and follow the shortest path to a window, a listener or a module variable.
6. **Fix the owner, not the object.** Clearing fields on the leaked component hides the retained shell.
7. **Automate**: run `npx memlab run --scenario scenario.js` nightly, or count instances in Puppeteer.

## Usual owners

| Retainer | Remedy |
|---|---|
| `window` or `document` listener | `addEventListener(..., { signal })` and one `abort()` at teardown |
| `setInterval`, unfinished `requestAnimationFrame` loop | Clear at unmount |
| `ResizeObserver`, `IntersectionObserver`, `MutationObserver` | `disconnect()` |
| Module-level `Map` keyed by id or element | Bounded size, or `WeakMap` for objects |
| Chart, map or editor instance | Its own `destroy()` or `dispose()` |
| `URL.createObjectURL` | `revokeObjectURL` after use |
| Store subscription or event emitter | Keep and call the unsubscribe function |

## Pitfalls

- **The console retains everything logged to it.** With DevTools open, `console.log(bigObject)` is the leak, and so is `$0` or a stored temporary variable.
- **Closures in one scope share a context.** A small callback that is still registered keeps alive a large array used only by its sibling.
- **React keeps the previous render's fiber**, so one detached tree per component type is normal. Two cycles later it should be gone.
- **`performance.memory` is coarse and Chromium only**, and excludes DOM, images and GPU memory. Use Task Manager's memory footprint column for the entire picture; a flat JS heap with growing footprint suggests canvases, blobs or video.
- **`<Activity>`, keep-alive routes and query caches** hold pages intentionally. Check their limits before calling it a leak.
- **`WeakRef` is not a fix** for forgotten cleanup; timing of collection is unspecified.

## Verify

- Rerun the identical scenario for 20 and 40 cycles; retained size differs by noise only.
- `queryObjects(Widget)` in the console returns the number of live widgets expected.
- `getEventListeners(window)` totals are constant between cycles.
- Leave the real page open for hours with live data and chart the footprint. Click through it afterwards to confirm charts, sockets and shortcuts still work, since over-eager cleanup breaks these.

## References

- [Chrome DevTools: fix memory problems](https://developer.chrome.com/docs/devtools/memory-problems)
- [Record heap snapshots](https://developer.chrome.com/docs/devtools/memory-problems/heap-snapshots)
- [MemLab](https://facebook.github.io/memlab/docs/intro)
