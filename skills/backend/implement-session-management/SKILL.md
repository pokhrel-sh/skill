---
name: implement-session-management
description: Build server-side web sessions with hardened cookies, rotation at login, idle and absolute timeouts, and immediate revocation. Use when stolen cookies stay valid after logout or password change, users are randomly logged out, session fixation is reported, "log out all devices" is needed, or choosing between sessions and stateless tokens. Not for token signing; see issue-and-validate-jwts-safely.
license: MIT
metadata:
  subcategory: identity
  technologies: http, cookies, redis, postgresql
  stage: implement
  level: mid
  environment: backend service
  tools: curl, browser devtools
  outputs: session store, cookie policy, revocation endpoints
  related: issue-and-validate-jwts-safely, prevent-csrf, harden-authentication-against-abuse, implement-browser-auth-token-flows, choose-redis-data-structures
  version: '1.0'
  provenance: original
---

# Implement session management

End state: possession of a live session record is the only way to be logged in, any session can be ended within one request, and a database leak does not reveal usable cookies.

## Decisions

- **Server-side session by default** for browsers talking to your own backend. A signed stateless cookie saves one lookup but cannot be revoked without a denylist, which is a session store again.
- **Timeouts** come from risk, not habit. NIST SP 800-63B-4 suggests at most 30 days overall at AAL1, and at most 24 hours overall with one hour of inactivity at AAL2. Enforce both on the server, since cookie expiry is only a hint to the browser.

## Workflow

1. **Generate 256 random bits** from a CSPRNG and give the browser that value. Store only its SHA-256. A slow password hash is unnecessary, because the input is already high entropy.
2. **Set the cookie**:

   ```http
   Set-Cookie: __Host-sid=RANDOM; Path=/; Secure; HttpOnly; SameSite=Lax
   ```

   The `__Host-` prefix makes browsers refuse a `Domain` attribute, so a compromised sibling subdomain cannot plant or overwrite it.

3. **Record** user id, created, last seen, authentication time and method, user agent and a revoked flag. Index by user id, or "log out everywhere" becomes a scan.
4. **Issue a new id at every privilege change**: login, second factor, impersonation start and end. Carry over only named keys from the anonymous session. This is the defence against fixation.
5. **Check on each request**: exists, not revoked, inside both limits, account still enabled.
6. **Revoke all other sessions** on password change, factor reset, email change and account disable. Revoke derived credentials too: refresh tokens, remember-me tokens, open WebSockets.
7. **Require recent authentication** for sensitive actions by comparing the authentication time, not the last-seen time.

## Pitfalls

- **Random logouts under parallel requests.** One request rotates the id while others are in flight with the old one. Allow the old id for a few seconds, only to be exchanged for the new session, or rotate only on privilege change.
- **Redis eviction looks like a logout bug.** With `maxmemory-policy allkeys-lru`, a traffic spike in cached data evicts sessions. Use a separate instance with `noeviction` and alert on memory.
- **A write per request.** Updating last-seen each time turns reads into writes. Update only when the stored value is older than a small fraction of the idle limit.
- **Logout that only clears the cookie.** A copy still works. Delete the record first, then clear with the same name, path and attributes, or the browser keeps the original.
- **`SameSite` as the entire CSRF defence.** It does not stop attacks from a sibling subdomain, and `Lax` still sends the cookie on top-level GET navigations.
- **Binding to IP address** logs out mobile users constantly. Use IP and user-agent changes as a risk signal that prompts re-authentication.
- **"Remember me" by a longer idle timeout** weakens every action. Use a separate rotating token that restores a low-privilege session.

## Verify

- Copy the cookie to another client, log out in the first, and replay it. The answer is 401.
- Set an attacker-chosen id before login. After login the id differs and the old one is unknown to the store.
- Change the password in browser A. Browser B's next request is refused.
- Hold a client active past the absolute limit. It must log in again despite constant activity.
- Dump the session table and try each stored value as a cookie. None authenticates.

## References

- [OWASP session management cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [NIST SP 800-63B-4: authentication and authenticator management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [IETF draft: Cookies, HTTP state management (rfc6265bis)](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/)
