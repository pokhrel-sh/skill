---
name: implement-openid-connect-login
description: Add "sign in with" Google, Microsoft, Apple or a corporate identity provider using OpenID Connect, validating ID tokens and linking accounts without takeover. Use when choosing the user key, matching users by email, hitting nonce or issuer mismatch, wiring logout, or supporting several providers. Not for API access tokens (implement-oauth-authorization-code-with-pkce) or SAML (implement-saml-sso-and-scim).
license: MIT
metadata:
  subcategory: identity
  technologies: openid-connect, oauth2, jwt
  stage: implement
  level: senior
  environment: backend service
  tools: oidc client library, curl
  outputs: login flow, account linking rules, negative tests
  related: implement-oauth-authorization-code-with-pkce, implement-session-management, implement-saml-sso-and-scim, issue-and-validate-jwts-safely, harden-authentication-against-abuse
  version: '1.0'
  provenance: original
---

# Implement OpenID Connect login

End state: a login resolves to exactly one local account by issuer and subject, a token minted for another application or tenant is refused, and linking a second provider requires proof of control.

## Workflow

1. **Use a certified client library.** Configure the issuer and let it load `/.well-known/openid-configuration`. Your work is the policy around it.
2. **Key the account on `(iss, sub)`.** OpenID Connect Core section 5.7 names that pair as the only stable unique identifier. Store `email` as an attribute.

   ```sql
   CREATE TABLE user_identities (
     issuer        text   NOT NULL,
     subject       text   NOT NULL,
     user_id       bigint NOT NULL REFERENCES users (id),
     email_at_link text,
     PRIMARY KEY (issuer, subject)
   );
   ```

   Subjects are case-sensitive and up to 255 ASCII characters, so avoid case-insensitive collations here.

3. **Validate the ID token** as Core section 3.1.3.7 lists: exact `iss`, `aud` containing your client id, signature with an expected algorithm, `exp`, and the `nonce` from this browser's attempt.
4. **Start your own session** and discard the ID token. Its `exp` bounds acceptance of the token, not the length of your session.
5. **Enforce freshness for sensitive actions** with `max_age` or `prompt=login`, then check `auth_time` yourself. Sending the parameter without checking the claim proves nothing.
6. **Handle logout in two parts**: end the local session, then offer RP-initiated logout. For enterprise customers, accept back-channel logout and index sessions by `sid`.

## Linking accounts

- Unknown `(iss, sub)` and the email already belongs to a local account: ask the user to sign in the existing way, then link. Never merge silently.
- Automatic linking is defensible only if the provider is authoritative for that mailbox's domain **and** asserts `email_verified: true`, and the local address was verified too. If the local account was pre-registered by an attacker with the victim's address, linking hands the attacker a shared account.

## Provider quirks

- **Microsoft Entra, multi-tenant apps**: the issuer contains the tenant id, so metadata from `common` holds a `{tenantid}` template. Match it against the token's `tid`, and check that tenant against your customer list. The `email` claim can be set by a tenant administrator, so it must not drive authorisation.
- **Google Workspace**: restrict to a company by validating the `hd` claim. The `hd` request parameter only filters the account chooser.
- **Apple**: the user's name is delivered on the first authorisation only, so persist it then. Users may choose a relay address.

## Pitfalls

- **State or nonce cookie missing with `response_mode=form_post`.** That callback is a cross-site POST, which omits `Lax` cookies. Set the short-lived transaction cookie to `SameSite=None; Secure`, or keep the query response mode.
- **`userinfo` for a different person.** Its `sub` must equal the ID token's `sub` before you use any of its claims.
- **Deleted and re-created provider accounts** get a new `sub`. Support needs an audited relink path, or they will ask engineers to edit rows.
- **Deprovisioned employees stay in.** OIDC says nothing after login. Bound session life, and use SCIM where contracts demand prompt removal.

## Verify

- Present an ID token issued for another client id, one from an unlisted tenant, one with a stale nonce and one signed with `none`. All fail, each with its own log reason.
- Pre-register a local account with someone else's address, then log in through the provider as that person. No automatic merge happens.
- Change the user's email at the provider and log in. It is the same account.
- Rotate the provider's signing key in a test issuer. Login continues without a restart.

## References

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html)
- [Microsoft identity platform: validate claims](https://learn.microsoft.com/en-us/entra/identity-platform/claims-validation)
- [Google: OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect)
