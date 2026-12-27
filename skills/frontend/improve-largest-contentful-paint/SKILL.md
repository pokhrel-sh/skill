---
name: improve-largest-contentful-paint
description: Lower Largest Contentful Paint by splitting field LCP into its four subparts and fixing the largest one. Use when Search Console or CrUX reports LCP over 2.5 s, Lighthouse flags "LCP request discovery", the hero image starts loading late, or lab scores are good while real users are slow. Not for encoding images; see optimize-web-images-and-fonts.
license: MIT
metadata:
  subcategory: performance
  technologies: html, javascript, web-vitals
  stage: optimize
  level: mid
  environment: browser
  tools: chrome devtools, web-vitals, webpagetest, crux
  outputs: subpart breakdown, targeted fixes, field comparison
  related: optimize-web-images-and-fonts, stream-server-rendered-html, record-performance-traces-in-devtools, set-performance-budgets, choose-web-rendering-strategy
  version: '1.0'
  provenance: original
---

# Improve Largest Contentful Paint

End state: the 75th percentile of real page loads is at or below 2.5 seconds on mobile, and you can name which subpart changed.

## Discover

Collect subparts from real users, since the LCP element differs by viewport, login state and consent banner:

```js
import { onLCP } from 'web-vitals/attribution';
onLCP(({ value, attribution: a }) => send({
  value, target: a.target, url: a.url,
  ttfb: a.timeToFirstByte, delay: a.resourceLoadDelay,
  load: a.resourceLoadDuration, render: a.elementRenderDelay,
}));
```

A healthy split is roughly 40% TTFB, under 10% load delay, 40% load duration, under 10% render delay. Work on whichever exceeds its share, not on image size by reflex.

## Workflow

**Load delay is large: the browser found the image late.**

1. Put a real `<img>` in the server HTML. CSS backgrounds, client-rendered heroes and carousels hide the URL from the preload scanner.
2. Remove `loading="lazy"` from it and add `fetchpriority="high"`, on that one image only.
3. If it must stay in CSS, add `<link rel="preload" as="image" fetchpriority="high">` with matching `imagesrcset` and `imagesizes`.

**Render delay is large: the file is there but not shown.**

4. Look for blocking stylesheets and synchronous scripts, web fonts on text LCP, entrance animations starting at `opacity: 0`, A/B snippets that hide the page, and content waiting for hydration.

**TTFB is large.**

5. Follow redirects first (`curl -sIL`), then CDN caching of HTML, then server time. Stream the shell if one slow query holds the page.

**Load duration is large.**

6. Serve a smaller file for the actual display size, from the same origin or a preconnected one.

## Pitfalls

- **Shrinking the image often moves nothing**, because the time saved in download reappears as render delay when scripts are the true bottleneck. Watch the total.
- **Preloading several "important" images** makes them compete with CSS and with each other.
- **Next.js 16 deprecates `priority` on `next/image`.** The `preload` prop replaces it but sets no fetch priority, so pass `fetchPriority="high"` as well.
- **Elements at `opacity: 0`, full-viewport backgrounds and low-detail placeholders are not candidates.** Adding a blurred placeholder does not improve the score; the real image still counts.
- **Lighthouse simulates a cold visit.** The field contains back/forward cache restores and repeat views, and may disagree in either direction.
- **LCP stops at the first click, key press or scroll**, so users who interact early report smaller values.
- **`Cache-Control: no-store` on HTML may exclude pages from the back/forward cache**, losing the cheapest fast loads you have.
- **CrUX covers 28 days.** A fix needs weeks to show fully there; use your own data for next-day feedback.

## Verify

- In a throttled trace, open the LCP insight and confirm the request starts within the first few of the waterfall.
- Watch the filmstrip: the hero appears in place and does not fade in or shift.
- Try the page with a consent banner shown, logged in, and on a 360 px wide screen, noting the LCP element in each.
- Compare field p75 per subpart for the week before and after, split by device.

## References

- [Optimize Largest Contentful Paint](https://web.dev/articles/optimize-lcp)
- [LCP definition](https://web.dev/articles/lcp)
- [web-vitals attribution build](https://github.com/GoogleChrome/web-vitals#attribution-build)
