---
name: implement-oauth-authorization-code-with-pkce
description: Implement the OAuth 2.0 authorization code flow with PKCE for web, SPA and native clients per RFC 9700, including state, issuer checks, exact redirect URIs and refresh token rotation. Use when seeing invalid_grant or redirect_uri_mismatch, storing tokens in localStorage, migrating off implicit or password grants, or users get logged out when tabs refresh together. Not for proving who the user is; see implement-openid-connect-login.
license: MIT
metadata:
  subcategory: identity
  technologies: oauth2, pkce, http
  stage: implement
  level: senior
  environment: backend service, browser, mobile
  tools: curl, browser devtools
  outputs: authorization flow, token storage design, attack tests
  related: implement-openid-connect-login, implement-browser-auth-token-flows, issue-and-validate-jwts-safely, implement-session-management, design-backend-for-frontend
  version: '1.0'
  provenance: original
---

# Implement OAuth authorization code with PKCE

End state: a stolen authorization code, a forged callback or a leaked refresh token each fails on its own, and no long-lived token is readable by page scripts.

## Decisions: who holds the tokens

| Client | Pattern |
|---|---|
| Server-rendered web app | Confidential client, tokens on the server, session cookie to the browser |
| SPA with any backend of yours | Backend for frontend: the same as above. RFC 10017 covers this and the weaker alternatives |
| SPA without a backend | Public client, access token in memory, rotated refresh token |
| Native app | Public client in the system browser, never an embedded web view (RFC 8252) |

## Workflow

1. **Read the server's metadata** at its RFC 8414 or OpenID discovery URL. Confirm that `code_challenge_methods_supported` contains `S256`.
2. **Create per-attempt secrets**: a `code_verifier` of 43 to 128 characters from a CSPRNG, and a `state`. Store both with the expected issuer, keyed by `state`, bound to this browser. One shared cookie slot breaks when a user opens two login tabs.
3. **Send** `response_type=code`, `code_challenge_method=S256`, the exact registered `redirect_uri` and minimum scopes.
4. **On callback, check in this order**: `state` matches this browser, `iss` equals the issuer you started with (RFC 9207), then `error`. Only afterwards redeem the code, once.
5. **Exchange from the backend** with the same `redirect_uri` and the verifier. Authenticate confidential clients with `private_key_jwt` or mTLS where offered.
6. **Redirect to a clean URL** immediately, so the code leaves history and `Referer`.
7. **Serialise refreshes.** Use one in-flight refresh per grant, through a row lock on the server or the Web Locks API in the browser. With rotation, two parallel refreshes look like theft and the server may revoke the grant.

## If you also run the authorization server

RFC 9700 requires exact string comparison of redirect URIs, except the port of localhost URIs for native apps. It also requires PKCE support, rejection of a `code_verifier` when no challenge was sent (downgrade defence), rotation or sender-constraining of public clients' refresh tokens, and no password grant.

## Pitfalls

- **The callback arrives without its cookie.** The transaction cookie was `SameSite=Strict`, and returning from the authorization server is a cross-site navigation. Use `Lax`.
- **`invalid_grant` has several causes**: code reused by a double-invoked effect or a link prefetch, expired code, wrong verifier, or a mismatched `redirect_uri`. Log which attempt and how old it was before retrying anything.
- **PKCE without checking support.** A server that ignores `code_challenge` gives no protection and no error, and `state` is then your only CSRF defence.
- **Using an access token as proof of login.** Any client can obtain one for the same user. Identity needs an ID token.
- **An open redirect in the client** (`/callback?next=https://...`) turns an exact redirect allowlist into a leak. Permit only local paths in `next`.

## Verify

- Replay a used code: the token endpoint refuses it and no session appears.
- Paste a victim-initiated callback URL into another browser. It fails on `state`.
- Swap one character of the verifier, and separately drop it. Both are rejected.
- Trigger 20 simultaneous API calls with an expired access token. Exactly one refresh request is sent.
- Search browser storage, history and server logs for token and code values. None appear.

## References

- [RFC 9700: Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
- [RFC 7636: Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636.html)
- [RFC 10017: OAuth 2.0 for Browser-Based Applications](https://www.rfc-editor.org/rfc/rfc10017.html)
- [RFC 9207: authorization server issuer identification](https://www.rfc-editor.org/rfc/rfc9207.html)
