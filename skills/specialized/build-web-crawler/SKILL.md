---
name: build-web-crawler
description: Build a crawler that respects robots.txt and per-host limits, avoids traps and duplicates, and recrawls by change rate. Use when a crawler gets blocked or complaints arrive, the frontier grows without bound, the same content is fetched under many URLs, or throughput stalls with idle workers. Not for driving one site's interface; see build-automation-with-devtools-protocol.
license: MIT
metadata:
  subcategory: search-and-ads
  technologies: http, python, go
  stage: implement
  level: senior
  environment: backend service
  tools: http client, queue or key-value store
  outputs: crawler service, politeness policy, frontier and dedup stores
  related: build-inverted-index-search-engine, prevent-ssrf, build-probabilistic-data-structures, implement-distributed-rate-limiting, build-automation-with-devtools-protocol
  version: '1.0'
  provenance: original
---

# Build a web crawler

End state: every host sees a predictable, identifiable and stoppable request rate, and fetch capacity goes to pages that are new or have changed.

## Workflow

1. **Establish permission**: terms of service, personal data and copyright depend on jurisdiction and purpose. Settle that before writing code. Never go around logins, paywalls or CAPTCHA.
2. **Identify yourself.** Send a fixed product token in the User-Agent with a URL that explains the bot and how to block it.
3. **Implement RFC 9309 literally.** The longest matching rule wins, and `Allow` wins a tie.

   | robots.txt response | Behaviour |
   |---|---|
   | 2xx | Obey; parse at least the first 500 KiB |
   | Redirect | Follow at least five hops |
   | 4xx | Treated as no restrictions |
   | 5xx or network failure | Assume complete disallow |

   Do not use a cached copy for more than 24 hours. `Crawl-delay` is not in the RFC, but honour it if present.
4. **Structure the frontier in two levels**: priority queues choose what matters; one queue per host enforces delay. Workers take the next host whose time has come, from a heap keyed by next permitted fetch. A single global queue puts consecutive links of one site together, which either hammers it or idles the pool.
5. **Set the delay from the response time**, for example ten times the last latency with a floor of one second. A slowing server then gets relief automatically. Obey `Retry-After` on 429 and 503.
6. **Limit by IP address as well as hostname**, since thousands of names can share one server.
7. **Normalise URLs**: lowercase host, drop fragments and default ports, sort query keys, remove known tracking parameters. Do not strip a trailing slash or lowercase paths.
8. **Deduplicate twice**: seen URLs before fetching, and content after fetching, using an exact hash plus SimHash or MinHash for near copies.
9. **Recrawl by observed change.** Use `If-None-Match` and `If-Modified-Since`, halve the interval after a change and lengthen it after none.

## Pitfalls

- Traps: calendars, faceted filters, session IDs in paths, soft 404s returning 200. Cap depth, URL length, repeated path segments and pages per host, and alert when a host yields many URLs with few distinct contents.
- **A crawler is an SSRF machine.** Links may resolve to `169.254.169.254` or internal hosts. Check the resolved address at connection time and again after every redirect.
- Decompression bombs and endless responses: cap decoded bytes and total time, not only the socket timeout.
- DNS becomes the bottleneck first. Run a caching resolver; blocking `getaddrinfo` calls limit concurrency invisibly.
- Rendering every page in a browser costs vastly more than fetching. Render only templates whose raw HTML lacks the content.
- `<a href>` relative links resolve against `<base>`, and `rel="canonical"` is a hint that spammers set falsely.

## Verify

- Run against a local server that logs arrivals: per-host spacing never drops below the configured delay, even with 100 workers and after a restart.
- The test server returns 503 for robots.txt, and no page is requested.
- A generated infinite calendar stops at the cap and raises an alert.
- Dashboards show pages per second, distinct-content ratio, 429 rate by host and the age of robots data.

## References

- [RFC 9309, Robots Exclusion Protocol](https://www.rfc-editor.org/rfc/rfc9309.html)
- [Sitemaps protocol](https://www.sitemaps.org/protocol.html)
- [HTTP caching, RFC 9111](https://www.rfc-editor.org/rfc/rfc9111.html)
