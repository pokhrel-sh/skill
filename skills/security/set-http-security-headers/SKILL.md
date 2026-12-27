---
name: set-http-security-headers
description: Set and ramp HTTP response headers for HSTS, framing, MIME sniffing, referrers, permissions, isolation and caching without breaking subdomains or popups. Use when a scanner grades the site badly, HSTS preload is proposed, OAuth popups fail after adding COOP, headers vanish on some nginx locations, or private pages show after logout. Not for script policy; see deploy-content-security-policy.
license: MIT
metadata:
  subcategory: web
  technologies: http, nginx
  stage: release
  level: mid
  environment: web server, cdn
  tools: curl
  outputs: header policy per route type, HSTS ramp plan, automated header test
  related: deploy-content-security-policy, configure-cors-correctly, prevent-csrf, configure-nginx-reverse-proxy, manage-certificate-lifecycle
  version: '1.0'
  provenance: original
---

# Set HTTP security headers

End state: each response type sends a small, tested set of headers, with the one hard-to-undo header (HSTS) reached in stages.

## Workflow

1. **Inventory first.** `curl -sI` the HTML page, an API response, a static asset, a redirect and an error page. Coverage usually differs among them.
2. **Apply the low-risk set everywhere**:

   ```nginx
   add_header X-Content-Type-Options "nosniff" always;
   add_header Referrer-Policy "strict-origin-when-cross-origin" always;
   add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;
   add_header Content-Security-Policy "frame-ancestors 'self'" always;
   ```

   Keep `X-Frame-Options: SAMEORIGIN` only for browsers too old for `frame-ancestors`.
3. **Ramp HSTS**: `max-age=300`, then a week, then a year, checking for HTTP-only hosts before each increase. Add `includeSubDomains` only after listing every subdomain, including internal ones that share the public domain.
4. **Mark personal responses `Cache-Control: no-store`** at the application, and send `Clear-Site-Data: "cache", "cookies", "storage"` on logout.
5. **Add `Cross-Origin-Opener-Policy`** with `same-origin-allow-popups` if you open an identity provider or payment window; plain `same-origin` severs the window reference those flows use.
6. **Delete obsolete headers**: `Public-Key-Pins`, `Expect-CT`, and any `X-XSS-Protection` other than `0`, since the old filter created vulnerabilities of its own.

## Decisions

- **Preload list?** Only when every present and future subdomain can serve HTTPS. It requires `max-age` of at least 31536000, `includeSubDomains` and `preload`. Removal takes months to reach users through browser releases.
- **`Cross-Origin-Embedder-Policy`?** Only if you need `SharedArrayBuffer` or precise timers. It breaks third-party images and frames that do not opt in.
- **`Cross-Origin-Resource-Policy: same-origin`** suits private API and file responses; use `cross-origin` for assets others embed.

## Pitfalls

- **Nginx inheritance drops headers silently.** One `add_header` inside a `location` discards all those from the enclosing `server`. Repeat them through an `include`, or use `add_header_inherit merge;` from 1.29.3.
- **Missing `always`** means errors go out bare, which is where reflected content often lives.
- **HSTS sent over plain HTTP is ignored**, as it is for IP addresses. To back out, serve `max-age=0` over valid HTTPS; an expired certificate under HSTS gives users no click-through.
- **`nosniff` exposes wrong MIME types.** Scripts served as `text/plain` stop loading, so fix types first.
- **`Referrer-Policy: no-referrer`** also makes some POST requests send `Origin: null`, which upsets CSRF checks based on origin.
- **Chasing the grade.** Scanners reward presence. A CSP containing `unsafe-inline` can score well and stop nothing.

## Verify

- An automated test requests one URL per response class, including a 404 and a 500, and asserts the exact header values once each. Duplicates from CDN and origin count as failure.
- Complete an OAuth login and a card payment in a real browser after any COOP change.
- Sign out, press Back: no account data is displayed.
- `curl -sI http://$HOST` returns a redirect to HTTPS on the same host before any cross-host redirect.

## References

- [OWASP HTTP headers cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html)
- [HSTS preload requirements](https://hstspreload.org/)
- [RFC 6797 HSTS](https://www.rfc-editor.org/rfc/rfc6797)
- [nginx headers module](https://nginx.org/en/docs/http/ngx_http_headers_module.html)
