---
name: harden-authentication-against-abuse
description: Defend login, signup, password reset and one-time-code endpoints against credential stuffing, enumeration, lockout abuse and SMS pumping. Use when failed logins spike, accounts are taken over with valid passwords, "user not found" differs from "wrong password", OTP bills jump, or password rules need updating to NIST SP 800-63B-4. Not for building passkeys; see implement-passkeys-webauthn.
license: MIT
metadata:
  subcategory: access
  technologies: http, argon2, redis
  stage: operate
  level: senior
  environment: backend service
  tools: metrics dashboard, load generator
  outputs: throttling policy, reset flow fixes, password policy, abuse alerts
  related: implement-passkeys-webauthn, implement-distributed-rate-limiting, implement-session-management, build-security-detection-rules, choose-cryptographic-primitives
  version: '1.0'
  provenance: original
---

# Harden authentication against abuse

End state: guessing and replaying passwords is slow from every angle, a real user cannot be locked out by a stranger, and recovery is no weaker than login.

## Discover

- Plot attempts, success ratio, distinct usernames and distinct source networks per hour. Credential stuffing shows a low success ratio over many usernames; targeted guessing shows one username.
- List every door: web, mobile API, legacy endpoint, OAuth password grant, GraphQL mutation, IMAP or basic auth. Attackers use the one without controls.

## Workflow

1. **Throttle on several keys at once**: account, IP, network prefix or ASN, device cookie, plus a global rate for failures. Distributed attacks stay under any single per-IP limit.
2. **Slow accounts down instead of locking them.** Escalating delay or a challenge avoids handing strangers a lockout button. NIST SP 800-63B-4 caps consecutive failures on an authenticator at 100; a far lower soft limit with step-up works better.
3. **Reject breached passwords at set and change time.** The Pwned Passwords range API takes the first five characters of the SHA-1 hash; send `Add-Padding: true` so response size reveals nothing.
4. **Apply current password rules**: at least 15 characters when the password is the only factor, 8 when it is used with another, allow at least 64, no composition rules, no scheduled expiry.
5. **Remove enumeration** in login, signup and reset: identical body, status and timing. Run a dummy hash verification for unknown users, since Argon2 time is otherwise a clear oracle.
6. **Fix recovery**: random single-use token, stored hashed, expiring in under an hour, invalidated by a newer request. Build the link from configured host, never the `Host` header. End other sessions after a reset.
7. **Bound one-time codes per account, not per code issued**; otherwise requesting a new code resets the guess budget.
8. **Offer a phishing-resistant factor** and make it the default for administrators.

## Decisions

- Success ratio rises while volume falls: attackers have a fresher credential list. Force a second factor on new devices now, tune thresholds later.
- SMS cost climbs with few completed verifications: this is toll fraud. Restrict destination countries, cap per number range, and require a challenge before sending.
- Bot challenge everywhere or only on risk? Only on risk; solving services make a universal challenge a tax on real users.

## Pitfalls

- **Counting only failures.** The successful logins in a stuffing wave are the victims; revoke those sessions and require a reset.
- **Trusting `X-Forwarded-For` as sent** gives every attacker unlimited addresses. Use the value your own proxy appended.
- **Push-approval fatigue.** Plain approve/deny prompts get accepted eventually; require number matching.
- **Hashing as a denial of service.** Parallel logins at 19 MiB each exhaust memory; put a concurrency limit in front of the hash.

## Verify

- Replay a synthetic distributed pattern in staging (many addresses, one attempt per account) and see the global control trigger.
- Compare latency distributions for known and unknown usernames over 1,000 requests; the medians overlap.
- With an attacker failing repeatedly on one account, its owner still signs in from a known device.

## References

- [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [OWASP credential stuffing prevention](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html)
- [OWASP forgot password cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
- [Pwned Passwords API](https://haveibeenpwned.com/API/v3#PwnedPasswords)
