---
name: implement-technical-seo-for-spas
description: Make JavaScript-heavy sites crawlable and correctly indexed with real links, status codes, metadata, canonicals, sitemaps and rendered-HTML checks. Use when pages are missing from Google, Search Console reports soft 404 or "Crawled - currently not indexed", link previews are blank, every route shares one title, or a noindex tag will not go away.
license: MIT
metadata:
  subcategory: quality
  technologies: html, react, nextjs, schema-org
  stage: implement
  level: mid
  environment: browser
  tools: search console url inspection, curl, rich results test
  outputs: metadata per route, sitemap, crawl report
  related: choose-web-rendering-strategy, migrate-nextjs-pages-to-app-router, sync-url-state-with-ui, internationalize-frontend-with-icu-messages, stream-server-rendered-html
  version: '1.0'
  provenance: original
---

# Implement technical SEO for SPAs

End state: every indexable URL returns its own title, description, canonical and main content in the initial HTML, missing pages return 404, and crawlers can reach all of it through plain links.

## Discover

Compare what is sent with what is rendered:

```bash
curl -s "$URL" | grep -iE '<title|rel="canonical"|name="robots"|property="og:'
curl -s -o /dev/null -w '%{http_code}\n' "$SITE/this-page-does-not-exist"
```

If the title is generic or the second command prints 200, begin there. Then use URL Inspection in Search Console, "View crawled page", for what Google actually rendered.

## Workflow

1. **Render indexable routes on the server or at build time.** Google does execute JavaScript, in a later queue; many AI crawlers and nearly all link-preview bots do not.
2. **Return true status codes.** For a pure SPA that cannot, redirect with JavaScript to a URL which the server answers with 404, or insert `noindex` on the error view.
3. **Use `<a href>` for navigation.** Click handlers on buttons and `#/route` fragments are not followed as pages.
4. **Set per-route metadata in the server HTML**: unique title, description, absolute canonical, Open Graph image with absolute URL, and `hreflang` pairs that point at each other.
5. **Add structured data** as JSON-LD for types you truly show (Product, Article, BreadcrumbList), matching visible content.
6. **Publish a sitemap** with canonical URLs only and an honest `lastmod`; split at 50,000 URLs. Reference it in `robots.txt`.
7. **Control parameters**: canonicalise tracking parameters, and keep endless filter combinations unlinked or `noindex`.

## Pitfalls

- **A `noindex` in the initial HTML cannot be removed by JavaScript.** Google may skip rendering when it sees one, so your script never runs. This often leaks from a staging template.
- **`robots.txt` Disallow does not remove a page from the index**, and prevents Google from seeing the `noindex` on it. Allow crawling until it is gone.
- **Blocking `/api/` or script paths** makes the rendered page empty for Google while users see nothing wrong.
- **Two canonicals**, one from the template and one injected by script, may cause both to be ignored. Client code must not change the canonical to a different value.
- **Googlebot does not scroll or click.** Infinite lists need paginated URLs with links; content behind "Load more" is not seen.
- **Googlebot declines permissions and keeps no storage between pages**, so content that depends on location or `localStorage` is absent.
- **Streaming commits to 200** before a late `notFound()`. Check existence before the shell is sent.
- **Prerendering for bots only** (dynamic rendering) is described by Google as a workaround, and tends to drift from what users see.

## Verify

- Crawl the site with JavaScript off and on, then diff titles, canonicals, link counts and word counts per URL.
- Paste URLs into Slack or a similar app and look at the preview; retry with `curl -A "Twitterbot/1.0"`.
- Navigate client-side from A to B and Back: title, canonical and `lang` in the DOM are those of the present page.
- Run the Rich Results Test on one URL per template.
- Watch indexed count and soft 404s in Search Console for several weeks following release.

## References

- [Google: JavaScript SEO basics](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics)
- [Google: consolidate duplicate URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls)
- [Sitemaps protocol](https://www.sitemaps.org/protocol.html)
- [Open Graph protocol](https://ogp.me/)
