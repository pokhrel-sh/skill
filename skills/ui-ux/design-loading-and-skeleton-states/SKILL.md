---
name: design-loading-and-skeleton-states
description: Decide what to show during waits by expected duration, using nothing, inline pending state, skeleton, progress or background work, with thresholds that avoid flicker and dead ends. Use when spinners flash on fast connections, when several spinners appear on one page, when a skeleton does not match what loads, or when a long job looks frozen. Not for layout shift metrics; see eliminate-cumulative-layout-shift.
license: MIT
metadata:
  subcategory: components
  technologies: css, html, any
  stage: design
  level: mid
  environment: browser, mobile
  tools: network throttling, screen recording
  outputs: wait-time matrix, loading state specification, timeout behaviour
  related: eliminate-cumulative-layout-shift, implement-optimistic-updates-with-rollback, handle-react-suspense-and-error-boundaries, design-empty-states, design-error-messages
  version: '1.0'
  provenance: original
---

# Design loading and skeleton states

End state: every wait has a treatment chosen from its measured duration, content arrives in the shape that was promised, and no wait can last forever.

## Discover

Measure before choosing. Record the median and 95th-percentile duration of each request from production, not localhost. A request that takes 80 ms at the median and 3 s at the 95th percentile needs a delayed indicator, not a permanent skeleton.

## Decisions

| Expected wait | Show |
|---|---|
| Under 100 ms | Nothing; it feels immediate |
| 100 ms to 1 s | Pressed or pending state on the control; keep old content visible |
| 1 to 10 s, known layout | Skeleton for the first load, dimmed old content for a refresh |
| 1 to 10 s, unknown layout | One spinner with a label for the whole region |
| Over 10 s | Determinate progress, what is happening, cancel, and permission to leave |
| Minutes | A background job with a status page and a notification |

## Workflow

1. **Separate first load, refresh, next page and mutation.** Only the first load has nothing to show. Replacing visible data with a skeleton on refresh takes information away.
2. **Delay the indicator** by 200-300 ms, and once shown keep it for at least 300-500 ms. The pair removes flicker at both ends.
3. **Pick boundaries by meaning.** One region that is read together loads together. Reveal from the top down so that later arrivals do not push what is being read.
4. **Draw the skeleton from the real component**: same row height, column widths and gaps, with typical item count. Text bars take the line height, not the font size. If you cannot predict the shape, do not use one.
5. **Keep static parts real**: titles, tabs, table headers and toolbars need no data.
6. **Report progress honestly.** Use counts ("312 of 900 rows") if known. Never let a bar run backwards or sit at 99%; name the final phase instead.
7. **Set an end for every wait.** At a stated time switch to "This is taking longer than usual", then to a failure with retry.
8. **Announce to assistive technology**: `aria-busy="true"` on the region, skeleton shapes `aria-hidden`, and one status message when loading takes over about a second, another on completion.

## Pitfalls

- **Skeletons for a wait of 150 ms** make a fast page feel slower.
- **A pending button that changes width** when its label becomes a spinner. Reserve the width, keep an accessible name and block repeat activation with `aria-disabled` plus a guard. `disabled` can drop focus.
- **Shimmer on forty elements** costs paint time and never stops. Animate one shared gradient, and drop the movement under `prefers-reduced-motion`.
- **Optimistic UI for irreversible things** such as payments. Show pending instead.
- **Nested boundaries** give spinner, then skeleton, then spinner. Count distinct frames per navigation.
- **Focus lost** when the element that triggered loading is replaced.

## Verify

- Record the screen at fast, "Slow 4G" and offline, and step through frames. Count visual changes from click to settled; aim for two or fewer.
- Overlay the last skeleton frame on the first content frame. Edges line up within a few pixels.
- Hang one request indefinitely in a mock. The page offers a way out at the stated time.
- Return a cached response in 20 ms: no indicator appears at all.

## References

- [NN/g: Response times, the three important limits](https://www.nngroup.com/articles/response-times-3-important-limits/)
- [NN/g: Skeleton screens 101](https://www.nngroup.com/articles/skeleton-screens/)
