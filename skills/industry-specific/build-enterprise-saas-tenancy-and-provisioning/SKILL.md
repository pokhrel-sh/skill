---
name: build-enterprise-saas-tenancy-and-provisioning
description: Add organisations, domain-verified SSO, SCIM provisioning, role mapping and clean offboarding to a B2B SaaS product. Use when an enterprise buyer demands SCIM, Entra ID or Okta provisioning fails its tests, deactivated employees keep access, users belong to several workspaces, or just-in-time login creates duplicates. Not for the protocol handshake; see implement-saml-sso-and-scim. Not for data partitioning; see design-multi-tenant-isolation.
license: MIT
metadata:
  subcategory: platforms
  technologies: scim, saml, openid connect
  stage: implement
  level: senior
  environment: saas backend
  tools: microsoft scim validator
  outputs: organisation and membership model, scim endpoint, offboarding flow
  related: implement-saml-sso-and-scim, design-multi-tenant-isolation, model-rbac-and-abac-authorization, implement-entitlements-and-plans, implement-session-management
  version: '1.0'
  provenance: original
---

# Build enterprise SaaS tenancy and provisioning

End state: the customer's directory is the authority on who has access, removal takes effect in minutes in all sessions and tokens, and nobody can join or take over an organisation by email address alone.

## Workflow

1. **Separate identity from membership.** `user` is a login; `membership` joins user and organisation with role, status and source (`manual`, `sso`, `scim`). Role columns on `user` fail on the first consultant who works for two customers.
2. **Verify domains by DNS record** before an organisation may enforce SSO for them, capture new sign-ups or manage existing accounts. Block public email domains.
3. **Bind SSO identities to connection plus subject**, not to email. If any connection may assert any address, one customer's administrator can log in as another customer's user. Accept only addresses in that organisation's verified domains.
4. **Implement SCIM with a separate token per organisation**, stored hashed, with overlap for rotation.
5. **Treat `active: false` as offboarding:** suspend membership, end sessions, revoke API keys and refresh tokens, remove from shared calendars and queues, and hand over owned objects. Keep the row, since directories reactivate people.
6. **Map groups to roles** in settings that the customer edits. Decide the result when a user is in two mapped groups: highest role or explicit priority.
7. **Keep one break-glass owner** able to log in without SSO, with strong MFA and alerts, for the day the certificate expires.

## SCIM behaviours that break integrations

- Microsoft Entra ID sends PATCH operation names capitalised (`Add`, `Replace`, `Remove`). Compare without regard to case.
- Return deactivated users in `GET` and filter queries. Entra expects the object to be missing only after a hard delete; hiding it leads to endless create attempts and `409` conflicts.
- After `DELETE`, RFC 7644 requires `404` for that ID, and the old record should not count as a conflict when the user is created again.
- `startIndex` begins at 1. Values under 1 mean 1.
- Entra expects group `displayName` to be unique, although the RFC does not.
- An unknown user is a `404` for a direct read, but an empty list with `200` for a filter query.

## Decisions

- **Just-in-time only or SCIM:** just-in-time creates accounts at login, but cannot remove anybody. If the customer asks about offboarding, they need SCIM.
- **Who wins on conflict:** when SCIM manages a membership, disable manual edits of synced fields in your interface. Otherwise the next sync reverts them without explanation.
- **Adopting existing accounts:** when a domain is claimed, notify users with personal data in those accounts and let them move it out before transfer.

## Pitfalls

- Long-lived JWT access tokens outlast suspension. Check membership status on each request, or keep the lifetime at a few minutes.
- Seat billing counts suspended members unless told otherwise, and customers notice.
- Initial sync of 20,000 users sends one request each. Rate limits that suit humans will stall it; return `429` with `Retry-After`.
- A group rename must not change permissions. Reference groups by ID.
- Audit exports are requested in nearly every enterprise review. Record actor, organisation and source of change from the start.

## Verify

- Run Microsoft's SCIM Validator, then a real Entra and a real Okta test tenant.
- Deactivate a user with an open browser, a mobile session and an API key; all three fail within the promised time.
- Configure a second test organisation to assert the first one's email address; login is refused.
- Remove and re-add the same person and check that history and ownership return.

## References

- [RFC 7644, SCIM protocol](https://www.rfc-editor.org/rfc/rfc7644.html)
- [RFC 7643, SCIM core schema](https://www.rfc-editor.org/rfc/rfc7643.html)
- [Microsoft Entra, develop a SCIM endpoint](https://learn.microsoft.com/en-us/entra/identity/app-provisioning/use-scim-to-provision-users-and-groups)
