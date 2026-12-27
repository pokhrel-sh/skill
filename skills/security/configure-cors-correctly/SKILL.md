---
name: configure-cors-correctly
description: Configure cross-origin resource sharing with exact origins, credential rules, preflight handling and cache-safe headers. Use when the console says "blocked by CORS policy", "No 'Access-Control-Allow-Origin' header is present" or "must not be the wildcard '*' when credentials mode is include", preflight returns 401, or an API reflects any Origin. Not for blocking forged writes; see prevent-csrf.
license: MIT
metadata:
  subcategory: web
  technologies: http, nginx, cors
  stage: debug
  level: junior
  environment: backend service, browser
  tools: curl, browser devtools
  outputs: origin allowlist, preflight handler, header tests
  related: prevent-csrf, set-http-security-headers, design-api-gateway-layer, deploy-content-security-policy
  version: '1.0'
  provenance: original
---

# Configure CORS correctly

End state: named origins can read the responses they need, everyone else gets no CORS headers, and caches never hand one origin's answer to another.

## Discover

Reproduce outside the browser, because the console message often hides the true failure:

```bash
curl -si -X OPTIONS "$API/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: PATCH" \
  -H "Access-Control-Request-Headers: authorization,content-type"
```

A 401, 404, 301 or 502 here is a routing or auth problem wearing a CORS label. Browsers do not follow redirects on a preflight.

## Workflow

1. **Decide whether you need it.** Serving the API under the same origin through a reverse proxy removes preflights and this whole configuration.
2. **Keep an allowlist of complete origins** (scheme, host, port) per environment and compare by equality. Echo the matched value; the header accepts one origin or `*`, never a list.
3. **Answer `OPTIONS` before authentication.** Preflights carry no cookies or `Authorization`, so an auth filter placed first rejects them all.
4. **Return the four headers deliberately**:

   ```text
   Access-Control-Allow-Origin: https://app.example.com
   Access-Control-Allow-Credentials: true        (only if cookies are used)
   Access-Control-Allow-Headers: authorization, content-type
   Vary: Origin
   ```

5. **Expose what scripts must read.** Beyond a short safelist, response headers such as `ETag`, `Location` or `X-Request-Id` are invisible without `Access-Control-Expose-Headers`.
6. **Set `Access-Control-Max-Age`.** Without it preflight results last five seconds. Browsers cap the value: about two hours in Chromium, 24 hours in Firefox.
7. **Configure one layer only**, the gateway or the application.

## Decisions

| API | Setting |
|---|---|
| Public, no credentials | `*`, with no credentials header |
| First-party SPA with cookies | Exact origins and credentials |
| Customer-owned domains | Look up the origin in tenant configuration; cache the lookup briefly |
| Server-to-server only | Send nothing |

## Pitfalls

- **Reflecting whatever `Origin` arrives, with credentials allowed**, lets any website read a signed-in user's data. Unanchored patterns do the same: `example.com` as a regex or suffix match accepts `evil-example.com`.
- **Allowing `null`.** Sandboxed iframes and `file:` pages send `Origin: null`, so any attacker page can obtain it.
- **Missing `Vary: Origin`** shows up as intermittent failure: the CDN cached the response for the first origin, and purging "fixes" it for an hour. Send it even when the origin was not allowed.
- **Wildcard in `Allow-Headers` does not include `Authorization`**, which must be named.
- **Nginx `add_header` applies to success and redirect codes only** unless `always` is given, so genuine 4xx and 5xx errors reach developers as CORS errors.
- **Two layers adding the header** yields "multiple values" and a total block.
- **CORS is not access control.** Simple cross-origin POSTs still execute; the browser merely withholds the reply. Non-browser clients ignore it completely.

## Verify

- Run the `curl` above with an allowed origin, a lookalike (`https://app.example.com.evil.test`), `null` and none. Only the first returns `Access-Control-Allow-Origin`.
- Force a 500 and confirm the front end can read its body.
- Request twice through the CDN with different origins; each response names its own.

## References

- [Fetch standard: CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol)
- [MDN CORS guide](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [MDN Access-Control-Max-Age](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Max-Age)
