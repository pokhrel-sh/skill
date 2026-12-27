---
name: optimize-web-images-and-fonts
description: Deliver correctly sized images in modern formats and small, early fonts without quality loss or layout movement. Use when phones download desktop-size photos, srcset picks the wrong file, a preloaded font is fetched twice, text stays invisible while fonts load, or next/image returns 400 after an upgrade. Not for building a resizing server; see build-image-transformation-service.
license: MIT
metadata:
  subcategory: performance
  technologies: html, css, avif, woff2, nextjs
  stage: optimize
  level: junior
  environment: browser
  tools: sharp, pyftsubset, chrome devtools
  outputs: responsive markup, image variants, subset fonts
  related: improve-largest-contentful-paint, eliminate-cumulative-layout-shift, compress-images-without-visible-loss, build-image-transformation-service, manage-color-profiles-in-images
  version: '1.0'
  provenance: original
---

# Optimize web images and fonts

End state: each device downloads an image close to its rendered pixel size, and each page loads at most two font files that are discovered early.

## Discover

Paste this into the console at phone and desktop widths to list oversized images:

```js
[...document.images].filter(i => i.naturalWidth && i.clientWidth)
  .map(i => ({ over: +(i.naturalWidth / (i.clientWidth * devicePixelRatio)).toFixed(1), src: i.currentSrc }))
  .filter(x => x.over > 1.5).sort((a, b) => b.over - a.over);
```

In the Network panel, filter by Font and look for unused weights, duplicates and files over about 50 KB.

## Workflow

### Images

1. **Keep originals untouched** and generate variants from them.
2. **Write honest `sizes`.** It describes layout width *before CSS is known*; when absent the browser assumes `100vw`.

   ```html
   <img src="/p/800.jpg" width="800" height="533" alt="Harbour at dawn" loading="lazy" decoding="async"
     srcset="/p/400.avif 400w, /p/800.avif 800w, /p/1200.avif 1200w"
     sizes="(min-width: 64rem) 33vw, (min-width: 40rem) 50vw, 100vw">
   ```

3. **Choose widths by spacing**: four to six steps between the smallest slot at 1x and the largest at 2x. Beyond 2x density the difference is rarely visible.
4. **Choose formats**: AVIF first for photographs, WebP where encoding time matters, SVG for logos, PNG or lossless WebP for screenshots with text. Compare by eye at 100%.
5. **Leave the LCP image eager**, and lazy-load everything below the fold.

### Fonts

1. **Reduce first**: one variable font or two static weights.
2. **Subset** to the scripts you serve:

   ```bash
   pyftsubset Inter.ttf --unicodes="U+0000-00FF,U+0131,U+0152-0153,U+2000-206F,U+20AC,U+2212" \
     --layout-features='*' --flavor=woff2 --output-file=inter-latin.woff2
   ```

   Declare the matching `unicode-range`, and check the licence permits modification.
3. **Self-host and preload one file**: `<link rel="preload" as="font" type="font/woff2" href="/f/inter-latin.woff2" crossorigin>`.
4. **Pick `font-display`**: `swap` with metric-matched fallback for brand text, `optional` when no swap is acceptable.

## Pitfalls

- **A font preload without `crossorigin` downloads twice**, even from the same origin.
- **`sizes="auto"`** works only on lazy images and is absent from Safari. Keep a normal list as a fallback: `sizes="auto, 50vw"`.
- **`srcset` choice is sticky.** Browsers keep an already cached larger file when the window narrows, so test with cache disabled.
- **Next.js 16 allows only `quality={75}` by default** and coerces others to the closest allowed value; direct `/_next/image` requests with another `q` receive 400. List values in `images.qualities`.
- **CDN format negotiation without `Vary: Accept`** serves AVIF to clients that cannot decode it.
- **Stripping metadata may drop the colour profile**, leaving wide-gamut photos dull. Convert to sRGB before stripping.
- **Subsetting removes glyphs quietly.** A customer's "Š" then appears in the fallback face.
- **Icon fonts** show letters or boxes when blocked and are read aloud; use SVG.

## Verify

- Rerun the console snippet at 360, 768 and 1440 px, at 1x and 2x: ratios stay below about 1.5.
- View AVIF output next to the original on skies, skin and red text, at real size.
- Render a page of names with diacritics, currency signs and dashes, then check Rendered Fonts in DevTools for fallback use.
- Reload on Slow 4G: text is readable immediately and each font URL occurs once.

## References

- [Responsive images](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Responsive_images)
- [Best practices for fonts](https://web.dev/articles/font-best-practices)
- [fontTools subset](https://fonttools.readthedocs.io/en/latest/subset/)
- [next/image](https://nextjs.org/docs/app/api-reference/components/image)
