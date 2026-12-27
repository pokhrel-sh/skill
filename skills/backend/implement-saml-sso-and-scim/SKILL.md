---
name: implement-saml-sso-and-scim
description: 'Add enterprise SAML 2.0 single sign-on and SCIM 2.0 provisioning per tenant, with safe assertion validation and Okta and Entra compatibility. Use when an enterprise customer requires SSO, assertions fail on audience or InResponseTo, a certificate expiry locks a customer out, or deactivated employees keep access because "active": "False" was ignored. Not for social or OIDC login; see implement-openid-connect-login.'
license: MIT
metadata:
  subcategory: identity
  technologies: saml, scim, okta, entra-id
  stage: implement
  level: senior
  environment: backend service
  tools: saml library, curl
  outputs: tenant connection model, acs endpoint, scim api, attack tests
  related: implement-openid-connect-login, build-enterprise-saas-tenancy-and-provisioning, implement-session-management, model-rbac-and-abac-authorization, design-multi-tenant-isolation
  version: '1.0'
  provenance: original
---

# Implement SAML SSO and SCIM

End state: an assertion is honoured only for the tenant whose identity provider signed it, offboarding in the directory ends access within a promised time, and a certificate change needs no engineer.

## Workflow

### SAML

1. **Offer OIDC first.** Both Okta and Entra support it, and it avoids XML signatures. Build SAML when the customer insists.
2. **Model a connection per tenant**: IdP entity id, SSO URL, several signing certificates, verified email domains, attribute mapping. Give each its own ACS URL, so the tenant is known before any XML is parsed.
3. **Use a mature library and patch it promptly.** Do not combine two XML parsers. The 2025 ruby-saml bypass (CVE-2025-25291 and CVE-2025-25292) came from two parsers disagreeing about which element had been signed.
4. **Validate in full**: signature with that tenant's stored certificate, not the one embedded in the message; `Issuer`; `Audience` equal to your entity id; `Recipient` equal to the ACS URL; `NotBefore` and `NotOnOrAfter` with a few minutes of skew; `InResponseTo` matching an outstanding request. Remember assertion ids until they expire, to stop replay.
5. **Read claims only from the element the signature covered.** Selecting the first `Assertion` in the document is how signature wrapping works.
6. **Match the user inside the tenant** by `(connection, NameID)`. Reject addresses outside the tenant's verified domains, or one customer's IdP can assert another customer's administrator.
7. **Handle certificate rollover**: accept old and new together, warn the customer 30 days ahead, and let their administrator upload.

### SCIM

1. Serve `/Users` and `/Groups` with a long random bearer token per tenant, stored hashed.
2. **Support what the clients send first**: `GET /Users?filter=userName eq "a@b.com"`. Return 200 with `totalResults: 0` when nothing matches, not 404. `startIndex` counts from 1.
3. **Accept both PATCH dialects for deactivation:**

   | Client | Operation |
   |---|---|
   | Okta | `"op": "replace"` with no `path`, value `{"active": false}` |
   | Entra, by default | `"op": "Replace"`, path `active`, value `"False"` as a string |

   Compare `op` without regard to case and coerce the string. In most languages `"False"` is truthy, so naive code keeps the user active and still returns 200. Entra's `aadOptscim062020` tenant-URL flag requests compliant behaviour.
4. **On `active: false`, end sessions and revoke API tokens**, not only future logins. Keep the user's records.

## Pitfalls

- **The ACS POST carries no `Lax` cookie**, since it is cross-site. Keep the request id on the server, keyed by `RelayState`, instead of in the session.
- **IdP-initiated login has no `InResponseTo`**, which allows login CSRF. Leave it off by default, per connection. An alternative is a bookmark that starts your own SP-initiated flow.
- **Enforced SSO with other doors open**: password login, reset links, OAuth and old API tokens must obey the same tenant setting. Leave one audited break-glass owner.
- **Entra syncs in cycles** of roughly 40 minutes, so never promise instant offboarding.
- **Group updates with thousands of members** time out if handled one row at a time.

## Verify

- Try: an unsigned assertion, a signed one wrapped around a forged one, another tenant's valid assertion, an expired one and a replay. All are refused.
- Run Okta's and Entra's own provisioning tests, then deactivate a user holding an open session. The next request fails.
- Replace the IdP certificate with both configured. No login fails.
- Put a comment inside the NameID (`admin@a.com<!---->.evil.com`). The full string is used or rejected, never truncated.

## References

- [SAML 2.0 core](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf)
- [RFC 7644: SCIM protocol](https://www.rfc-editor.org/rfc/rfc7644.html)
- [Microsoft Entra: SCIM compliance issues](https://learn.microsoft.com/en-us/entra/identity/app-provisioning/application-provisioning-config-problem-scim-compatibility)
- [GitHub: bypassing SAML with parser differentials](https://github.blog/security/sign-in-as-anyone-bypassing-saml-sso-authentication-with-parser-differentials/)
