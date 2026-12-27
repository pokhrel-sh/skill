---
name: record-performance-traces-in-devtools
description: Capture a representative Chrome performance trace and read it to name the function, style recalculation or request responsible for slowness. Use when a page or interaction feels slow and the cause is unknown, when traces from a fast laptop show nothing, when a flame chart is confusing, or when a performance claim needs evidence.
license: MIT
metadata:
  subcategory: quality
  technologies: chrome-devtools, javascript
  stage: debug
  level: mid
  environment: browser
  tools: chrome devtools performance panel, puppeteer
  outputs: saved trace, annotated cause, before and after comparison
  related: improve-interaction-to-next-paint, improve-largest-contentful-paint, find-browser-memory-leaks, profile-cpu-with-flame-graphs, design-trustworthy-benchmarks
  version: '1.0'
  provenance: original
---

# Record performance traces in DevTools

End state: a saved trace, recorded under stated conditions, in which one marked block explains most of the delay, plus a second trace showing the change.

## Workflow

### Record

1. **Use a production build in a guest or incognito window.** Extensions and development builds add main-thread work of their own.
2. **Throttle to your users.** In capture settings choose calibrated low-tier or mid-tier presets; otherwise start with 4x CPU and Slow 4G. Throttling is relative, so a fast laptop at 4x can still beat a cheap phone.
3. **Record the shortest useful span**: the reload button for loading, or record, one interaction, stop. Ten-second traces hide the 300 ms that matters.
4. **Mark your own phases** so the trace speaks your language:

   ```js
   performance.mark('filter:start');
   applyFilter();
   performance.measure('filter', {
     start: 'filter:start',
     detail: { devtools: { track: 'App', trackGroup: 'Search', color: 'primary' } },
   });
   ```

5. Repeat three times. If the shape differs, find out why before analysing.

### Read

1. **Start from the symptom, not the flame chart.** Go to the Interactions track (or LCP marker) and select the time range from the input to the following frame.
2. **Classify the time** in the Summary for this range:

   | Dominant | Next look |
   |---|---|
   | Scripting | Bottom-up tab, grouped by URL, sorted by self time |
   | Rendering | Recalculate Style and Layout entries: element count and "forced reflow" initiator |
   | Painting | Large layers, filters and shadows; turn on paint flashing |
   | Idle or waiting | Network track: which request everybody is waiting for |

3. **Bottom-up answers "what is expensive"; Call tree answers "who asked for it".** Use both.
4. **Look for repetition.** Many thin identical bars are loops or layout thrashing, and no single bar appears slow.
5. **Check Insights**, then mute third parties with "Dim 3rd parties" to see your own part.
6. **For long style work** enable "CSS selector stats" in a separate recording.
7. **Annotate and save** the trace with the finding.

## Pitfalls

- **Red-cornered tasks are over 50 ms, which is not necessarily the problem.** Work outside the user's waiting time may be harmless.
- **Selector stats, advanced paint instrumentation and memory recording slow the page** considerably. Never compare such a trace with one that lacks them.
- **Minified names** need source maps loaded; add them locally rather than profiling a development build.
- **Self time and total time**: optimising a function with high total and little self time achieves nothing by itself.
- **The profiler samples.** Functions shorter than about a millisecond may be missing, and inlined ones are assigned to their caller.
- **A warm HTTP cache or active service worker** transforms load traces. Decide which case you are studying.
- **Shared traces include URLs, and may contain page content and screenshots.** Check before attaching them to a public issue.
- **An open console with live logging** costs time in itself.

## Verify

- State the finding as a sentence with a number, for example "layout forced by `measureRow` takes 180 of 240 ms".
- Test the explanation: stub this function through Local Overrides and record again. The block disappears and the delay falls accordingly.
- After the fix, load both traces and compare the same selected range, median of three.
- Use the feature once without DevTools on a real mid-range phone, connected through `chrome://inspect` if you need its trace.

## References

- [Performance panel reference](https://developer.chrome.com/docs/devtools/performance/reference)
- [Performance extensibility API](https://developer.chrome.com/docs/devtools/performance/extension)
- [Avoid layout thrashing](https://web.dev/articles/avoid-large-complex-layouts-and-layout-thrashing)
