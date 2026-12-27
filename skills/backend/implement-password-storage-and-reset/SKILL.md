---
name: implement-password-storage-and-reset
description: Store passwords with Argon2id or bcrypt, upgrade legacy hashes without forcing resets, set NIST-aligned password rules and build a reset flow that cannot be hijacked. Use when finding MD5 or SHA-256 password hashes, long passwords being truncated, reset links that work twice or point at an attacker's host, or login CPU spikes. Not for login throttling; see harden-authentication-against-abuse.
license: MIT
metadata:
  subcategory: identity
  technologies: argon2, bcrypt, postgresql
  stage: implement
  level: mid
  environment: backend service
  tools: password hashing library
  outputs: hashing module, legacy migration, reset flow, tests
  related: harden-authentication-against-abuse, implement-passkeys-webauthn, implement-session-management, send-transactional-email-reliably, choose-cryptographic-primitives
  version: '1.0'
  provenance: original
---

# Implement password storage and reset

End state: a leaked table is expensive to crack from the day you deploy, not after everyone logs in again, and a reset link works once, briefly, for one account.

## Workflow

### Storage

1. **Choose Argon2id** through a library that emits the PHC string format, so parameters travel with each hash. OWASP's floor is 19 MiB of memory, 2 iterations and parallelism 1. Raise memory until one hash costs what your login latency allows. If FIPS validation is required, use PBKDF2-HMAC-SHA-256 with at least 600,000 iterations.
2. **Budget capacity.** Memory per hash times concurrent logins must fit in RAM. Cap concurrent hashing with a semaphore and shed the excess, or a login flood becomes an out-of-memory kill.
3. **Wrap legacy hashes today.** Compute `argon2id(old_sha256)` for every row offline and mark the scheme. On the next successful login, verify through the wrapper, then store a direct Argon2id hash. Waiting for logins alone leaves dormant accounts weak forever.
4. **Rehash on login** whenever the stored parameters are below the current target (`needs_rehash` in most libraries).
5. **Set policy per NIST SP 800-63B-4**: at least 15 characters when the password is the only factor, 8 when it is one of several, a permitted maximum of at least 64, a check against breached and common values, no composition rules and no scheduled expiry.

### Reset

1. Answer the request identically whether or not the account exists, and queue the email so timing matches too.
2. Generate 32 random bytes and store only the SHA-256 with user id, expiry (start at 30 minutes) and used-at. Issuing a new token invalidates older ones.
3. Build the link from a configured base URL, never from the `Host` or `X-Forwarded-Host` header.
4. Consume atomically, and act only when a row returns:

   ```sql
   UPDATE password_resets
   SET used_at = now()
   WHERE token_hash = $1 AND used_at IS NULL AND expires_at > now()
   RETURNING user_id;
   ```

5. In the same transaction set the password, revoke all sessions and refresh tokens, and cancel outstanding resets. Then notify the user. Send them to the ordinary login, where a second factor still applies.

## Pitfalls

- **bcrypt reads only 72 bytes.** Many implementations silently ignore the rest, so two long passphrases with the same start match. Some newer libraries raise an error instead, which turns an upgrade into login failures. Pre-hash with HMAC and base64, or cap the length in bytes, not characters.
- **Raw-digest pre-hashing.** Binary SHA output may contain a zero byte, at which C-based bcrypt stops. Encode it first.
- **Mail scanners consume links.** Corporate gateways fetch URLs. Make GET render a form and let only POST use the token.
- **A pepper without a version.** You cannot rotate it without every user's password unless it is applied as encryption over the hash with a key id.
- **User enumeration through timing.** Skipping the hash for unknown users answers in 2 ms instead of 200. Verify against a fixed dummy hash.
- **Reset bypassing MFA.** Mailbox access must not disable the second factor.

## Verify

- Use a reset link twice, after expiry, and after requesting another. All three fail.
- Request a reset with a forged `Host`. The emailed URL is unchanged.
- Compare response time distributions for known and unknown accounts over 200 login and reset requests.
- Query the table for each scheme marker. No bare legacy hash remains after the wrap job.
- Load-test logins at the concurrency cap. Memory stays inside the container limit.

## References

- [OWASP password storage cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [OWASP forgot password cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
- [NIST SP 800-63B-4: passwords](https://pages.nist.gov/800-63-4/sp800-63b.html#password)
- [RFC 9106: Argon2](https://www.rfc-editor.org/rfc/rfc9106.html)
