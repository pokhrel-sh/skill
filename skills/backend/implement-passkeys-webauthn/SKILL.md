---
name: implement-passkeys-webauthn
description: Add passkey registration and sign-in with WebAuthn Level 3, covering RP ID choice, conditional UI autofill, server verification, synced credentials and account recovery. Use when replacing passwords, seeing NotAllowedError or SecurityError from navigator.credentials, passkeys work on one subdomain but not another, or signature counters lock out users. Not for password hashing; see implement-password-storage-and-reset.
license: MIT
metadata:
  subcategory: identity
  technologies: webauthn, fido2, javascript
  stage: implement
  level: senior
  environment: browser, backend service, mobile
  tools: webauthn server library, browser virtual authenticator
  outputs: credential table, registration and login ceremonies, recovery policy
  related: implement-password-storage-and-reset, implement-session-management, harden-authentication-against-abuse, implement-openid-connect-login
  version: '1.0'
  provenance: original
---

# Implement passkeys with WebAuthn

End state: users can sign in without typing an identifier, the server verifies every ceremony field, losing a device does not mean losing the account, and recovery is not weaker than the passkey.

## Decide the RP ID first

The RP ID is permanent for each credential: changing it orphans every passkey. Choose the registrable domain (`example.com`), not `login.example.com`, unless sibling subdomains are untrusted. For several country domains, serve `/.well-known/webauthn` on the RP ID's host with an `origins` list. Clients must support at least five distinct domain labels there and may stop beyond that, so do not plan on twenty brands.

## Workflow

1. **Use a maintained server library** for CBOR and COSE. Spend your effort on policy and storage.
2. **Store per credential**: id (unique), user id, public key, sign count, transports, backup-eligible and backup-state flags, created, last used and a user-visible name.
3. **Create options**: a challenge of at least 16 random bytes, single-use and bound to the session; `user.id` of 64 random bytes, never an email or its hash; `residentKey: "required"`; `excludeCredentials` for existing ones; attestation `none` unless policy demands device models. Offer ES256 (-7) and RS256 (-257), the latter for Windows Hello.
4. **Enrol after a normal login**, once the user has just re-authenticated. That is when acceptance and trust are highest.
5. **Sign in through autofill**: put `autocomplete="username webauthn"` on the field and call `get()` with `mediation: "conditional"` and an empty `allowCredentials`, after checking `isConditionalMediationAvailable()`.
6. **Verify on the server**: `type`, challenge, exact origin from an allowlist, RP ID hash, user-presence bit, user-verification bit if you required it, then the signature. Find the account through `userHandle` and check that the credential belongs to it.
7. **Clean up**: after a user deletes a passkey on your site, call `PublicKeyCredential.signalUnknownCredential` or `signalAllAcceptedCredentials` where supported, so the password manager stops offering a dead one.

## Pitfalls

- **Rejecting on the signature counter.** Synced passkeys commonly report 0 forever. Compare only when either value is non-zero, and treat a regression as a risk signal. The specification calls it a sign, not proof, of cloning.
- **`NotAllowedError` is deliberately vague**: cancelled, timed out, or no matching credential. Do not tell the user which. Offer the alternative method.
- **A pending conditional request blocks a modal one.** Abort it with an `AbortController` before starting a button-initiated ceremony.
- **`userVerification: "preferred"` read as multi-factor.** The bit may be unset. If the login must count as two factors, set `required` and check the flag.
- **Challenge expiry with autofill.** A login page left open for an hour submits an expired challenge. Refresh the conditional request before then.
- **Native apps present different origins**, such as `android:apk-key-hash:...`. Add them to the allowlist and publish the app association files.
- **Leaking accounts** by returning real credential ids for a typed username. The username-less flow avoids it.

## Recovery

Ask for a second passkey on another platform, or issue single-use recovery codes. If email reset alone removes the passkey requirement, email is your real security level: delay the change, notify all channels and revoke sessions.

## Verify

- With the browser's virtual authenticator, test success, wrong origin, replayed challenge, wrong user handle and a cleared verification bit. Only the first passes.
- Register on one ecosystem and sign in from another device by QR code.
- Delete the credential on the server and try again. The message explains the next step.
- Walk through losing every device, as a user and as an attacker who controls the mailbox.

## References

- [Web Authentication Level 3](https://www.w3.org/TR/webauthn-3/)
- [Verifying an authentication assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion)
- [Passkeys developer resources](https://passkeys.dev/docs/intro/what-are-passkeys/)
