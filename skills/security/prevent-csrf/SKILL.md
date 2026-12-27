---
name: prevent-csrf
description: Protect cookie-authenticated state changes from cross-site request forgery using Fetch Metadata checks, Origin fallback, SameSite cookies and tokens where needed. Use when a session cookie authorises POST requests, "CSRF token mismatch" or 403 errors appear after a frontend split, SameSite=None is required, or an audit flags login CSRF. Not for cross-origin read access; see configure-cors-correctly.
license: MIT
metadata:
  subcategory: web
  technologies: http, cookies
  stage: implement
  level: mid
  environment: backend service, browser
  tools: curl, browser devtools
  outputs: request-origin middleware, cookie attributes, bypass tests
  related: configure-cors-correctly, implement-session-management, set-http-security-headers, implement-browser-auth-token-flows, secure-nextjs-server-actions
  version: '1.0'
  provenance: original
---

# Prevent CSRF

End state: every state-changing request authenticated by something the browser attaches automatically is rejected unless it provably came from your own pages.

## Discover

- List ambient credentials: cookies, HTTP Basic, client certificates, Windows integrated auth. Endpoints accepting only an `Authorization` header set by script are not exposed.
- Find state changes on `GET`, method-override headers or `_method` fields, and body parsers that accept `text/plain` as JSON. Each sidesteps a common defence.
- Note every sibling subdomain and who controls it. A marketing site on `promo.example.com` is same-site with your app.

## Workflow

1. **Move state changes off `GET` and `HEAD`.** `SameSite=Lax` sends cookies on top-level navigations by design.
2. **Check `Sec-Fetch-Site` in middleware**, before routing, for unsafe methods:

   ```python
   SAFE = {"GET", "HEAD", "OPTIONS"}

   def is_forged(method, headers, own_origins):
       if method in SAFE:
           return False
       site = headers.get("Sec-Fetch-Site")
       if site is not None:
           return site not in ("same-origin", "none") and headers.get("Origin") not in own_origins
       origin = headers.get("Origin")
       return origin is not None and origin not in own_origins
   ```

   The final branch lets through requests with neither header, which are non-browser clients or very old browsers. For money movement or account changes, refuse those as well.
3. **Set cookies explicitly**: `__Host-` prefix, `Secure`, `HttpOnly`, `Path=/`, `SameSite=Lax`. The prefix stops a sibling subdomain from planting a cookie of that name.
4. **Protect login and account linking.** Forged login puts the victim in the attacker's account. Tie the pre-login state to the browser, and check `state` in OAuth callbacks.
5. **Add tokens only where headers cannot decide**: old browsers in scope, or untrusted sibling origins that must post. Use the framework's synchroniser token, or an HMAC over the session ID and a random value; an unsigned double-submit cookie is defeated by cookie injection.

Go 1.25 and later ship the header logic as `http.CrossOriginProtection`.

## Decisions

- Separate API subdomain: list the exact front-end origin; do not accept all `same-site` traffic unless every subdomain is equally trusted.
- Embedded in partners' pages with `SameSite=None`: cookies give no protection at all, so the header check or a token carries the whole burden.
- `SameSite=Strict`: good for a second cookie required by sensitive actions; as the only session cookie it logs people out when they arrive from email links or an identity provider.

## Pitfalls

- **Relying on the browser default for SameSite.** Chromium treats a missing attribute as Lax but allows top-level cross-site POST for about two minutes after the cookie is set; Firefox and Safari do not apply that default.
- **`Sec-Fetch-*` is only sent to HTTPS and localhost**, so plain-HTTP staging silently exercises the fallback.
- **"Our API needs JSON, so forms cannot call it"** fails when the parser ignores `Content-Type`.
- **Any XSS defeats all of this**, since the script is same-origin.

## Verify

- From a page on another site, auto-submit a form to a state-changing endpoint with a live session; expect 403 and no database change.
- Repeat from a sibling subdomain, with `Content-Type: text/plain`, and with `Sec-Fetch-Site` stripped by a proxy.
- Webhooks and mobile clients still succeed.

## References

- [OWASP CSRF prevention cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [Go net/http CrossOriginProtection](https://pkg.go.dev/net/http#CrossOriginProtection)
- [MDN Sec-Fetch-Site](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Sec-Fetch-Site)
