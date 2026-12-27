---
name: improve-interaction-to-next-paint
description: Find and fix the slow interactions behind a poor INP using field attribution, long animation frames, task splitting and cheaper rendering. Use when INP is above 200 ms, clicks and typing feel delayed, a menu opens late, Total Blocking Time looks fine but users complain, or a tag manager slows every tap.
license: MIT
metadata:
  subcategory: performance
  technologies: javascript, react, web-vitals
  stage: optimize
  level: senior
  environment: browser
  tools: web-vitals, chrome devtools performance panel
  outputs: ranked interactions, split handlers, field comparison
  related: record-performance-traces-in-devtools, eliminate-unnecessary-react-renders, virtualize-long-lists-and-tables, shrink-javascript-bundles, improve-largest-contentful-paint
  version: '1.0'
  provenance: original
---

# Improve Interaction to Next Paint

End state: p75 INP is at or under 200 ms, and the worst interactions paint feedback first and do the rest afterwards.

## Discover

Lab tools cannot report INP without someone interacting. Start with field attribution to learn *which* control and *which* phase:

```js
import { onINP } from 'web-vitals/attribution';
onINP(({ value, attribution: a }) => send({
  value, target: a.interactionTarget, type: a.interactionType, load: a.loadState,
  input: a.inputDelay, processing: a.processingDuration, present: a.presentationDelay,
  script: a.longestScript?.entry.sourceURL, fn: a.longestScript?.entry.sourceFunctionName,
}));
```

Script detail comes from Long Animation Frames, which only Chromium provides, though Safari and Firefox now report the timing itself.

## Workflow

| Dominant phase | Meaning | Do |
|---|---|---|
| Input delay | The main thread was busy before your handler | Split start-up work, defer third-party tags, hydrate less or later |
| Processing | Your handlers are slow | Paint feedback, then continue in another task |
| Presentation delay | Rendering is slow | Smaller DOM, virtualise, avoid forced layout, cut `ResizeObserver` cascades |

1. **Reproduce the reported target** in DevTools with 4x to 6x CPU throttling and record it.
2. **Split at the paint boundary**: update the visible state, yield, then do analytics, storage and calculations.

   ```js
   const yieldToMain = () =>
     globalThis.scheduler?.yield ? scheduler.yield() : new Promise(r => setTimeout(r));

   button.addEventListener('click', async () => {
     showPending();
     await new Promise(r => requestAnimationFrame(() => setTimeout(r)));
     for (const chunk of chunks(items, 200)) { process(chunk); await yieldToMain(); }
   });
   ```

   Safari lacks `scheduler.yield`, so keep the fallback.
3. **In React**, keep the input's own state urgent and mark the heavy consequence with `startTransition` or `useDeferredValue`.
4. **Move pure computation to a worker** when a single step exceeds 50 ms and cannot be divided.
5. **Audit tags.** Click listeners on `document` from analytics run inside every interaction's processing time.

## Pitfalls

- **`await` on an already resolved promise does not yield.** Microtasks run before paint.
- **`requestAnimationFrame` alone runs before the paint**, so work inside it still delays the frame. The timer inside it is what lets the frame through.
- **Debouncing a handler does not help the interaction that fires it**; it only reduces repeats.
- **`startTransition` splits rendering, not your function.** A 300 ms loop inside the callback still blocks, and one component taking 300 ms cannot be interrupted midway.
- **Hover and scrolling are not measured**; taps, clicks and key presses are. A janky scroll needs different metrics.
- **`alert`, `confirm` and synchronous storage** count in full as processing time.
- **web-vitals v6 sends no processed event entries by default** (`includeProcessedEventEntries`), so upgraded dashboards may lose a field.
- **In a single-page app one INP covers the whole visit.** Chrome 151+ can report per soft navigation with `reportSoftNavs: true`; otherwise attach the route to each report.

## Verify

- Record the same interaction before and after at the same throttling, comparing the three phases and not only the sum.
- Interact during load, straight after first paint, as well as when idle.
- Confirm that the visible result is still correct if the user clicks twice or navigates while deferred work is running.
- Field p75 for the target element falls within days of release, on low-end Android in particular.

## References

- [Interaction to Next Paint](https://web.dev/articles/inp)
- [Optimize long tasks](https://web.dev/articles/optimize-long-tasks)
- [Long Animation Frames API](https://developer.chrome.com/docs/web-platform/long-animation-frames)
- [Measuring soft navigations](https://developer.chrome.com/docs/web-platform/soft-navigations)
