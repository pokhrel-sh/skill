---
name: eliminate-cumulative-layout-shift
description: Locate and remove unexpected layout movement from images, fonts, ads, banners and late data, including shifts that only happen after load. Use when CLS exceeds 0.1, lab CLS is zero but the field is poor, users tap the wrong button because content jumped, or text reflows when the web font arrives.
license: MIT
metadata:
  subcategory: performance
  technologies: css, html, web-vitals
  stage: debug
  level: junior
  environment: browser
  tools: chrome devtools, web-vitals
  outputs: list of shifting elements, reserved space css, field comparison
  related: optimize-web-images-and-fonts, design-loading-and-skeleton-states, improve-largest-contentful-paint, implement-fluid-type-and-spacing
  version: '1.0'
  provenance: original
---

# Eliminate Cumulative Layout Shift

End state: p75 CLS is at or below 0.1, with late content appearing in space that was already reserved.

## Discover

CLS is the worst burst of shifts (gaps under 1 second, at most 5 seconds long) over the page's *whole life*. Lab tools stop after load, so a field value above the lab value means scrolling, navigation or late widgets. Paste this and use the page for a minute:

```js
new PerformanceObserver(list => {
  for (const e of list.getEntries()) if (!e.hadRecentInput)
    console.log(e.value.toFixed(4), Math.round(e.startTime), e.sources.map(s => s.node));
}).observe({ type: 'layout-shift', buffered: true });
```

Only Chromium emits these entries, though the movement harms everyone. In production send `largestShiftTarget` and `loadState` from the web-vitals attribution build.

**The listed node is the victim.** Look for what was inserted or resized directly above it.

## Workflow

1. **Media**: put `width` and `height` attributes on every `<img>` and `<video>` with `height: auto` in CSS. Browsers derive the ratio before download. Use `aspect-ratio` for embeds.
2. **Late data**: give fallbacks the final height, measured, not guessed. For unpredictable lists insert below the fold or behind a "Show 3 new" button.
3. **Banners, consent, promos**: overlay them with `position: fixed`, or render them in the server HTML. Never push content after first paint.
4. **Ads**: reserve the most commonly served size with `min-height`, and do not collapse unfilled slots in view.
5. **Fonts**: match the fallback's metrics:

   ```css
   @font-face {
     font-family: "Inter Fallback";
     src: local("Arial");
     size-adjust: 107%;
     ascent-override: 90%;
     descent-override: 22%;
     line-gap-override: 0%;
   }
   ```

   Calculate values with a tool such as Fontaine or Capsize; `next/font` does this automatically. Safari only gained the ascent and descent overrides in late 2026, so preload the font also.
6. **Animation**: move with `transform`, not `top`, `height` or margins.

## Pitfalls

- **Shifts within 500 ms of a tap or key press are excused; scrolling is not input.** An accordion fetching for 800 ms before expanding therefore counts. Open the space immediately and fill it later.
- **`loading="lazy"` images without dimensions** shift only when scrolled to, invisible to Lighthouse.
- **A scrollbar appearing** moves centred layouts. Use `scrollbar-gutter: stable`.
- **`content-visibility: auto` without `contain-intrinsic-size`** makes everything below jump during scrolling.
- **Client-only components in server-rendered pages** occupy no space until hydration.
- **`transform` does not shift the element itself**, but removing one that keeps an element in place may.
- **CLS ignores tiny regions and scales by distance**, so an irritating button that moves 20 px may score low. Fix those also.

## Verify

- Enable "Layout Shift Regions" in the Rendering tab, reload on Slow 4G, and scroll to the bottom. No flashes over content.
- Repeat with the font blocked, with an ad unfilled, and with an account that has zero and many items.
- Check at 360 px width, where a one-line heading becomes two when fonts swap.
- After release, compare field p75 and the ranking of shift targets; the previous top entry is gone.

## References

- [Cumulative Layout Shift](https://web.dev/articles/cls)
- [Optimize CLS](https://web.dev/articles/optimize-cls)
- [size-adjust](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@font-face/size-adjust)
