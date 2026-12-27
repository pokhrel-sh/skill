---
name: build-image-transformation-service
description: Design an on-demand image resize and format service behind a CDN that stays fast and cannot be used to exhaust memory or fetch internal URLs. Use when building an endpoint like /resize?w=400, when sharp or libvips workers grow in memory or get OOM-killed, when CDN hit rates are poor because of Accept or arbitrary widths, or when uploads contain decompression bombs.
license: MIT
metadata:
  subcategory: images
  technologies: libvips, sharp, nodejs, cdn
  stage: design
  level: senior
  environment: backend service, cdn
  tools: sharp, curl, load generator
  outputs: URL scheme, transformation worker, cache policy, limits
  related: compress-images-without-visible-loss, secure-file-uploads, prevent-cache-stampedes, handle-image-metadata-and-privacy, automate-imagemagick-safely
  version: '1.0'
  provenance: original
---

# Build an image transformation service

The design goal is that nearly every request is a CDN hit, each miss does bounded work once, and no URL a stranger can type creates work you did not plan.

## Workflow

1. **Make originals immutable** in object storage under a content hash. Derivatives are disposable and rebuilt from them.
2. **Close the parameter space.** Accept a short list of widths (for example 320, 640, 960, 1280, 1920) or signed URLs, never free integers. `w=401`, `w=402` and so on is both a cache-busting attack and a hit-rate problem.
3. **Canonicalise before caching.** Sort parameters, apply defaults, round width up to the next allowed value, and redirect or rewrite to one URL.
4. **Negotiate format at the edge.** Reduce `Accept` to one token (`avif`, `webp` or `jpeg`) and put that in the cache key. `Vary: Accept` alone splits the cache by browser version, because the header strings differ.
5. **Check the header before decoding.** Read dimensions, frame count and format; reject anything over your pixel budget. A few kilobytes of PNG can declare 30000 by 30000.

   ```js
   const image = sharp(input, { limitInputPixels: 50_000_000, failOn: 'error' });
   const meta = await image.metadata();
   if (!['jpeg', 'png', 'webp', 'heif'].includes(meta.format)) throw new Error('unsupported');
   const out = await image.rotate().resize({ width, withoutEnlargement: true })
     .toFormat(format, { quality }).toBuffer();
   ```

   sharp's default limit is 268 million pixels, about a gigabyte once decoded to RGBA.
6. **Bound concurrency by memory, not by CPU count alone.** libvips already uses a thread per core for each image. Limit simultaneous jobs with a queue, and shed load with 503 once it is full.
7. **Collapse duplicate misses** with a per-key lock or the CDN's origin shield, then store the result with `Cache-Control: public, max-age=31536000, immutable`.

## Decisions

- **Pre-generate** when sizes are few and most uploads get viewed. **On demand** when the catalogue is large and mostly cold.
- **AVIF on the request path** can take far longer than WebP. Serve WebP on the first miss and produce AVIF in the background if p95 matters.
- **libvips over ImageMagick** for servers: it streams regions and shrinks while loading JPEG, so memory stays roughly flat with input size.

## Pitfalls

- **Memory that never falls** under glibc is usually allocator fragmentation from many threads, not a leak. Run the worker with jemalloc and compare RSS before hunting objects.
- **Orientation**: resize without `rotate()` and portrait phone photos lie on their side once EXIF is stripped.
- **`?url=` sources** are a server-side request forgery hole. Fetch by asset ID, or resolve and check the address against private ranges after every redirect.
- **SVG input** can reference external resources and run scripts when served from your origin. Rasterise it in a sandbox, or refuse it.
- **Animated files**: sharp reads only the first frame unless `animated: true`, and the pixel limit then has to count every frame.
- **Cached errors**: a one-year header on a 500 or a placeholder is permanent. Set headers after success only.

## Verify

- Replay a day of real URLs and report the hit ratio and origin transforms per second before and after canonicalisation.
- Send a declared 30000 by 30000 PNG, a truncated JPEG, a 2,000-frame GIF and a text file named `.jpg`. Each gets a 4xx within 100 ms, and RSS does not move.
- Fire 200 simultaneous requests for one cold key; the counter shows a single transform.
- Run at the concurrency limit for an hour. Memory plateaus below the container limit.
- Upload a photo carrying GPS data and confirm the derivative has none.

## References

- [sharp: constructor options](https://sharp.pixelplumbing.com/api-constructor)
- [sharp: performance and concurrency](https://sharp.pixelplumbing.com/performance)
- [libvips: how it works](https://www.libvips.org/API/current/how-it-works.html)
- [MDN: Vary header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Vary)
