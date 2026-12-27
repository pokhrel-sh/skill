---
name: implement-browser-auth-token-flows
description: Handle OAuth sessions in browser apps with a backend-for-frontend or in-memory tokens, single-flight refresh, multi-tab coordination and complete logout. Use when tokens sit in localStorage, parallel 401s trigger several refreshes and log the user out, silent iframe renewal stopped working, or one tab stays signed in after logout. Not for the authorization request itself; see implement-oauth-authorization-code-with-pkce.
license: MIT
metadata:
  subcategory: data
  technologies: oauth, oidc, javascript, http-cookies
  stage: implement
  level: senior
  environment: browser
  tools: browser devtools, playwright
  outputs: token handling design, request client, logout and expiry tests
  related: implement-oauth-authorization-code-with-pkce, implement-session-management, prevent-csrf, prevent-cross-site-scripting, choose-browser-storage
  version: '1.0'
  provenance: original
---

# Implement browser auth token flows

End state: an XSS bug cannot read a long-lived credential, one expiry causes one refresh per credential, and logout ends the session everywhere.

## Decisions

RFC 10017 (OAuth 2.0 for Browser-Based Applications) ranks three architectures, strongest first:

| Architecture | Tokens live in | Choose when |
|---|---|---|
| Backend for frontend (BFF) | Server; browser has only a session cookie | Default whenever you can run a small server on your site |
| Token-mediating backend | Refresh token on the server, access token in the browser | The browser must call resource servers directly |
| Browser-only client | Memory | Purely static hosting and limited-risk data |

If the app and API are your own and share a site, plain session cookies suffice; OAuth in the browser adds nothing.

## Workflow

### Backend for frontend

1. Exchange the code server-side as a **confidential** client with PKCE.
2. Set `Secure; HttpOnly; SameSite=Strict; Path=/` with no `Domain`, and a `__Host-` (or `__Host-Http-` where supported) name prefix.
3. Require a custom header such as `X-CSRF: 1` on every proxied call. It forces a CORS preflight that you never approve for other origins, which `SameSite` does not cover for sibling subdomains.
4. Proxy to an allow-list of upstream hosts and paths. A dynamic path parameter is a request-forgery risk.
5. Expose `/bff/user` for display claims and let 401 mean "start login".

### Tokens in the browser

1. Keep the access token in a module variable or a worker, with a lifetime of minutes.
2. Refresh with rotation, once at a time across tabs:

   ```js
   let inFlight = null;
   export function refresh() {
     inFlight ??= navigator.locks.request('auth-refresh', async () => {
       const shared = await readFreshTokenFromOtherTab();
       return shared ?? await callTokenEndpoint();
     }).finally(() => { inFlight = null; });
     return inFlight;
   }
   ```

3. On a 401 replay the original request **once** after refreshing, then give up and go to login.
4. Share results through `BroadcastChannel`. Passing the short-lived access token to a same-origin tab is acceptable; the refresh token never travels.

## Pitfalls

- **Rotation plus parallel refresh equals logout.** Reusing a rotated token looks like theft, so the server revokes the entire family. This is the usual cause of "random" sign-outs.
- **Hidden-iframe renewal depends on third-party cookies** and fails in browsers that block them unless the identity provider shares your site.
- **HttpOnly does not stop XSS from acting.** Injected script can still send requests while the page is open; the cookie only prevents exfiltration.
- **Service workers do not protect tokens**, as RFC 10017 explains: injected code can open a new flow in an iframe.
- **`SameSite=Strict` cookies are absent on the first navigation from an external link or the provider's redirect.** Land on a page that then makes a same-site request.
- **Client clocks are wrong.** Schedule from `expires_in` relative to receipt, never by comparing `exp` with `Date.now()`.
- **Decoding a JWT in the browser is for display only**, never for access decisions.
- **Pages restored from the back/forward cache** show signed-in content after logout. Recheck on `pageshow` when `event.persisted`.

## Verify

- Expire the access token, then trigger ten requests in each of two tabs: the token endpoint is called once per refresh token, no rotated token is reused, and all requests succeed.
- Search `localStorage`, `sessionStorage`, IndexedDB and `document.cookie` in the console; no refresh token is found.
- Log out in tab A. Tab B leaves protected views, Back shows no private data, and replaying the old session cookie with `curl` returns 401.
- Set the device clock two hours ahead and sign in.
- Call the BFF from a page on another origin without the custom header. It is refused.

## References

- [RFC 10017: OAuth 2.0 for Browser-Based Applications](https://www.rfc-editor.org/rfc/rfc10017.html)
- [RFC 9700: OAuth 2.0 security best current practice](https://www.rfc-editor.org/rfc/rfc9700.html)
- [Web Locks API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Locks_API)
