---
name: configure-cloudflare-cdn-and-waf
description: Configure Cloudflare caching, WAF, rate limiting and origin protection for a website or API. Use when cf-cache-status shows DYNAMIC or BYPASS, when HTML is not cached or private pages are, when managed rules block real users, when attackers hit the origin directly, or on 521, 525 and 526 errors.
license: MIT
metadata:
  subcategory: cloudflare
  technologies: cloudflare, cdn, waf
  stage: operate
  level: mid
  environment: cloudflare
  tools: curl, cloudflare api, terraform
  outputs: cache rules, waf and rate limiting rules, locked down origin
  related: build-cloudflare-workers, design-cache-invalidation-strategy, set-http-security-headers, manage-cloud-dns-and-cutovers
  version: '1.0'
  provenance: original
---

# Configure Cloudflare CDN and WAF

End state: cacheable responses are served from the edge, personalised ones never are, rules were observed before they blocked, and the origin refuses traffic that skipped Cloudflare.

## Discover

Read the cache status before changing rules:

```bash
curl -sI "https://$HOST/$ASSET" | grep -iE 'cf-cache-status|cache-control|set-cookie|age'
```

| Status | Meaning |
|---|---|
| `DYNAMIC` | Not eligible: no cached file extension and no Cache Rule |
| `BYPASS` | Eligible, but the origin response forbids it (`Set-Cookie`, `private`, `no-store`) |
| `MISS` repeatedly | Cached, then evicted or keyed too finely, often by query string |

## Workflow

1. **Protect the origin first.** Set TLS mode to Full (strict). Then use Cloudflare Tunnel, or allow only Cloudflare IP ranges *and* require authenticated origin pulls with your own certificate. The shared global certificate proves only that some Cloudflare account sent the request.
2. **Cache deliberately.** By default Cloudflare caches by file extension, not MIME type, and never HTML or JSON. Add a Cache Rule for specific anonymous paths, and exclude requests that carry the session cookie.
3. **Drive TTL from the origin** with `Cloudflare-CDN-Cache-Control` for the edge and `Cache-Control` for browsers. Without headers, a cacheable 200 is kept for 120 minutes and a 404 for 3.
4. **Fix cookies on static files.** One `Set-Cookie` makes a response uncacheable. Remove it at the origin, or in a Cache Response Rule.
5. **Deploy managed rules in Log mode** for a week of normal traffic, review matches by rule ID, add narrow exceptions, then enforce.
6. **Rate limit by a real identity**: API key, session or JWT claim where available, and IP only as a fallback. Mobile carriers and offices share addresses.

## Pitfalls

- **Rules run in phases, not in the order you made them**: redirects and URL rewrites, custom rules, rate limiting, then managed rules, with Cache Rules later. A custom-rule `Skip` can bypass later phases, so a broad one for "our office IP" also disables managed rules there.
- **Rate counters are per data centre and lag by a few seconds.** A distributed client exceeds the nominal limit. Use the feature against floods, and enforce exact quotas in the application.
- **An Edge TTL that ignores origin headers will store personalised pages.** Use it only on paths that never vary by user.
- **Path rules based on extensions invite cache deception.** `/account/x.css` may return the account page and be cached. Return 404 for unknown suffixes and enable Cache Deception Armor.
- **The origin's old IP is already public** in DNS history. Change the address after enabling the proxy, or keep the firewall closed to everyone else.
- **The origin sees Cloudflare's IPs.** Restore the client address from `CF-Connecting-IP`, and trust that header only on connections from Cloudflare; otherwise fail2ban blocks your own CDN.
- **526 means the origin certificate failed strict validation**, 525 a failed handshake, 521 a refused connection, often the origin's own firewall.

## Verify

- Request a page twice, anonymously. The second response is `HIT` with a growing `age`.
- Log in as two users and fetch the same URL. Neither sees the other's data, and both responses are `BYPASS` or `DYNAMIC`.
- `curl --resolve "$HOST:443:$ORIGIN_IP" "https://$HOST/"` from outside is refused.
- Purge one URL and confirm `MISS`, then `HIT`.

## References

- [Default cache behavior](https://developers.cloudflare.com/cache/concepts/default-cache-behavior/)
- [Cache response statuses](https://developers.cloudflare.com/cache/concepts/cache-responses/)
- [Ruleset phases](https://developers.cloudflare.com/ruleset-engine/reference/phases-list/)
- [Authenticated origin pulls](https://developers.cloudflare.com/ssl/origin-configuration/authenticated-origin-pull/)
