---
name: choose-web-rendering-strategy
description: Pick static, incremental, server, streaming, partial or client rendering per route from freshness, personalisation, SEO and cost constraints. Use when starting a web app, arguing SPA versus SSR, when hosting bills or TTFB rise after moving to SSR, or when a marketing site and a logged-in dashboard are forced through one mode. Not for framework syntax; see configure-nuxt-rendering-and-data or control-nextjs-caching-and-revalidation.
license: MIT
metadata:
  subcategory: rendering
  technologies: html, react, vue, svelte, astro
  stage: design
  level: senior
  environment: browser
  tools: curl, webpagetest, chrome devtools
  outputs: route rendering matrix, decision record
  related: stream-server-rendered-html, control-nextjs-caching-and-revalidation, configure-nuxt-rendering-and-data, implement-technical-seo-for-spas, build-astro-islands-sites
  version: '1.0'
  provenance: original
---

# Choose a web rendering strategy

End state: a table assigns every route group a mode, a freshness bound and a cache location, with the constraint that forced each choice.

## Discover

Answer these per route group, not per application:

1. Is the first view the same for all visitors? If it differs, is the difference a small region or the whole page?
2. How stale may it be: until the next deploy, minutes, or not at all?
3. Must crawlers and link-preview bots read it? Preview bots generally execute no JavaScript.
4. How many distinct URLs exist, and how many are visited in a week?
5. Where is the data relative to the renderer? An edge renderer calling a single-region database pays the distance on every query.

## Decisions

| Situation | Mode |
|---|---|
| Same for all, changes on publish, up to a few thousand URLs | Static at build |
| Same for all, many URLs or frequent edits | Incremental static with on-demand purge by tag |
| Mostly shared with a personalised corner | Static shell plus streamed hole, server island or client fetch |
| Personalised, needs fast first content or SEO | Server render with streaming |
| Behind login, long sessions, heavy interaction | Client-rendered SPA served from a CDN |
| Content pages with a few widgets | Islands |

When two rows fit, take the one higher in the table: it has fewer moving parts at 3 a.m.

## Workflow

1. Fill the matrix from analytics and product answers.
2. Prototype the hardest route in its proposed mode against production-like data and measure TTFB, LCP and INP on a mid-range phone.
3. Decide the cache key at the same time. Anything in the HTML that varies by cookie, locale or experiment is part of that key, or must move out of the HTML.
4. Write down the failure behaviour: what a visitor sees when the origin is down in each mode. Static and incremental keep serving; SSR does not.
5. Estimate cost as renders per day multiplied by CPU per render, including bots, which often dominate long-tail URLs.

## Pitfalls

- **SSR does not remove hydration cost.** The page looks ready sooner and stays unresponsive until scripts run, which can worsen INP while LCP improves.
- **Reading a cookie in the root layout** makes every page beneath it dynamic. Check framework build output for routes that changed mode.
- **Experiments split at the edge** multiply cache entries by variant. Assign at the CDN and include only the variant in the key.
- **Build-time rendering of 200,000 pages** turns a typo fix into an hour-long deploy. Prerender the popular head and generate the rest on demand.
- **`Vary: Cookie` effectively disables shared caching**, since nearly every visitor has a unique analytics cookie.
- **SPA fallbacks return 200 for missing pages**, which search engines record as soft 404s.

## Verify

- `curl -s $URL | grep "$KEY_PHRASE"` proves which content is in the first response for each mode.
- `curl -sI $URL` twice: cache status and `Age` match the matrix.
- Change a record and time how long each route group takes to show it, against the promised bound.
- Load each prototype with CPU throttling and click the primary action as soon as it is visible. A dead click means the hydration plan is wrong.

## References

- [Rendering on the Web](https://web.dev/articles/rendering-on-the-web)
- [HTTP caching (RFC 9111)](https://www.rfc-editor.org/rfc/rfc9111.html)
- [Google: JavaScript SEO basics](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics)
