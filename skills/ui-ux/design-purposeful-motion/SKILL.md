---
name: design-purposeful-motion
description: Decide where animation helps, then set duration, easing, choreography, interruption and reduced-motion behaviour, and review it frame by frame. Use when transitions feel sluggish or random, when motion makes people dizzy, when elements jump on fast clicks, when every section fades in on scroll, or when a team needs motion tokens. Not for frame-rate problems; see record-performance-traces-in-devtools. Not for games; see add-juice-and-feedback.
license: MIT
metadata:
  subcategory: evaluation
  technologies: css, javascript
  stage: design
  level: mid
  environment: browser, mobile
  tools: browser devtools, screen recording
  outputs: motion purpose list, duration and easing tokens, reduced-motion variants
  related: polish-interface-details, design-loading-and-skeleton-states, add-juice-and-feedback, build-design-token-pipeline, record-performance-traces-in-devtools
  version: '1.0'
  provenance: original
---

# Design purposeful motion

End state: every animation has a stated job, finishes before the user wants to act, can be interrupted, and has a calm version.

## Workflow

1. **List existing motion and give each a job**: shows where something came from, links two states, confirms input, directs attention to a change, or covers a wait. Remove those without a job.
2. **Set the frequency budget.** What is seen a hundred times a day gets under 150 ms or nothing. Rich motion is for rare moments such as first success.
3. **Choose tokens**:

   | Use | Duration | Easing |
   |---|---|---|
   | Hover, press, toggle | 80-150 ms | ease-out |
   | Menu, tooltip, small panel entering | 150-200 ms | decelerate, such as `cubic-bezier(0.05, 0.7, 0.1, 1)` |
   | Dialog, sheet, large area | 200-300 ms | the same |
   | Any exit | About two thirds of its entrance | accelerate |
   | Movement between two on-screen places | 200-350 ms, growing with distance | `cubic-bezier(0.2, 0, 0, 1)` |
   | Continuous rotation or progress | As needed | linear |

4. **Keep the geometry truthful.** A menu grows from its button; a drawer returns to the edge it came from. Set `transform-origin` accordingly.
5. **Limit choreography**: one leading element, and followers offset by 20-40 ms with a total under about 300 ms, however many items there are.
6. **Specify interruption.** On reversal, continue from the current position. CSS transitions do that by themselves; keyframe animations restart from the beginning. Input stays accepted while things move.
7. **Write the reduced variant** under `prefers-reduced-motion: reduce`: replace travel, zoom, parallax and spin with a short fade or an instant change. Keep feedback that carries meaning.

## Decisions

- **Springs** for things the user drags or throws, since they take over the finger's velocity. **Fixed curves** for system-initiated changes.
- **Animate `transform` and `opacity`** by default. Animate height only for small areas, or fade the content while the container snaps.
- **Autoplaying movement over five seconds** beside other content needs pause, stop or hide (WCAG 2.2.2, A). Nothing may flash more than three times in a second (2.3.1, A).

## Pitfalls

- **Large areas moving, scroll-linked parallax and zoom** are what trigger vestibular symptoms. Small movement near the pointer seldom does.
- **`animation: none` in the reduced variant** means that `animationend` never fires, so code waiting for it hangs. Do not make logic depend on the event, or use a very short duration.
- **Entrance fades on scroll** delay reading, leave blank areas for fast scrollers and hide content if the script fails.
- **Slow-looking apps.** A 400 ms transition on each navigation adds itself to every step, whatever the server does.
- **`ease-in` for entrances** starts slowly, just when the user is looking for a response.
- **Focus moved to an element that is still off-screen** or `visibility: hidden`. Order the focus change after it becomes visible.
- **Animated counters** on figures people need to read.

## Verify

- Play at 10% in the DevTools Animations panel. Look for jumps in the first and last frame, wrong origins and overlapping text.
- Record the screen at 60 fps and step through frames for one open and close; compare measured with specified duration.
- Trigger open and close five times in a second. The end state is right and nothing jumps.
- Emulate `prefers-reduced-motion: reduce`, then inspect `document.getAnimations()` after each interaction. Only listed exceptions remain.
- Use the feature twenty times in a row. If you begin to wait for it, shorten it.

## References

- [WCAG 2.2: Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html)
- [WCAG 2.2: Pause, Stop, Hide](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html)
- [MDN: prefers-reduced-motion](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion)
- [MDN: Document.getAnimations()](https://developer.mozilla.org/en-US/docs/Web/API/Document/getAnimations)
