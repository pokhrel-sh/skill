---
name: issue-and-validate-jwts-safely
description: Sign and verify JSON Web Tokens with pinned algorithms, typed tokens, strict issuer and audience checks, JWKS rotation and a revocation plan. Use when an API accepts tokens meant for another service, seeing "invalid signature" after a key rotation, alg none or HS256/RS256 confusion is reported, or tokens stay valid after an account is disabled. Not for browser sessions; see implement-session-management.
license: MIT
metadata:
  subcategory: identity
  technologies: jwt, oauth2, python
  stage: implement
  level: senior
  environment: backend service
  tools: jwt library, curl
  outputs: token profile, verifier, key rotation runbook, negative tests
  related: implement-session-management, implement-oauth-authorization-code-with-pkce, rotate-cryptographic-keys, implement-openid-connect-login, federate-workload-identity-without-static-keys
  version: '1.0'
  provenance: original
---

# Issue and validate JWTs safely

End state: each API accepts exactly one kind of token from known issuers for itself, keys rotate with no failed requests, and you can state in minutes how long a disabled user keeps access.

## Decide whether you need a JWT

A JWT pays off when a verifier cannot cheaply reach the issuer. For one application with a database, an opaque random token is simpler and revocable. If immediate revocation is mandatory across services, use opaque tokens with introspection (RFC 7662), or accept a lookup per request.

## Workflow

1. **Write a token profile**: issuer, audience per API, lifetime, claims, `typ` and algorithm. For OAuth access tokens adopt RFC 9068, whose `typ` is `at+jwt`. Distinct types stop an ID token or an email-verification token from being presented as an access token.
2. **Sign asymmetrically** (ES256, or Ed25519 where all verifiers support it) once more than one party verifies. With HS256 every verifier can also mint.
3. **Pin everything in the verifier.** Never take the algorithm or a key URL from the token.

   ```python
   import jwt

   jwks = jwt.PyJWKClient(JWKS_URL, lifespan=300)

   def verify(token: str) -> dict:
       key = jwks.get_signing_key_from_jwt(token)
       claims = jwt.decode(
           token, key.key, algorithms=["ES256"],
           issuer=ISSUER, audience=THIS_API, leeway=30,
           options={"require": ["exp", "iss", "aud", "sub"]},
       )
       if jwt.get_unverified_header(token).get("typ", "").lower() != "at+jwt":
           raise jwt.InvalidTokenError("wrong token type")
       return claims
   ```

   PyJWT requires no claims by default, so without `require` a token lacking `exp` never expires.

4. **Keep lifetimes short**, typically 5 to 15 minutes, and renew with a refresh token whose record you control.
5. **Plan revocation by urgency.** Wait out the lifetime for ordinary logout. For disablement, publish a per-user "not valid before" time that verifiers compare with `iat`; it stays far smaller than a list of token ids.
6. **Rotate in four moves**: publish the new key in the JWKS, wait longer than every verifier's cache, start signing with it, and remove the old key only after the maximum token lifetime plus leeway.

## Pitfalls

- **`kid` misses as an attack.** Refetching the JWKS on each unknown `kid` lets anyone make you hammer the issuer. Refetch at most once per cooldown period.
- **Emergency rotation differs from routine.** After a key leak you remove the old key immediately and accept that all sessions fail. Write that runbook separately.
- **HMAC and public-key confusion.** A verifier that passes one key to a library accepting both families will treat the public key as an HMAC secret. An allowlist with a single family closes this.
- **Weak HS256 secrets** can be brute-forced offline from any captured token. Use at least 256 random bits, never a phrase.
- **Blocklisting `none`** was bypassed with `noNE`. Use an allowlist.
- **Signed is not encrypted.** Claims are readable by any holder and appear in logs. Leave out personal data.
- **Roles embedded in the token** are stale for its lifetime, and large group lists overflow header limits (nginx defaults to 8 KB per header buffer), giving a 400 only for your most privileged users.

## Verify

- Build tokens with: another audience, another issuer, no `exp`, expired beyond the leeway, `alg` none, HS256 signed with the public key, and an ID token. All seven are refused.
- Rotate keys in staging under constant traffic with no 401 responses.
- Disable an account and time the last accepted request against the stated maximum.
- Flood with random `kid` values. The issuer sees at most one JWKS fetch per cooldown.

## References

- [RFC 8725: JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html)
- [RFC 9068: JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html)
- [RFC 7662: OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html)
- [PyJWT API reference](https://pyjwt.readthedocs.io/en/stable/api.html)
