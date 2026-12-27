---
name: model-rbac-and-abac-authorization
description: Choose and build an authorization model (roles, attributes or relationships) with central decisions, permission-based checks, filtered lists and testable policy. Use when role checks are scattered as if user.role == "admin", role count explodes per customer, sharing and nested folders appear, or list endpoints cannot apply the same rule as detail endpoints. Not for auditing existing endpoints for IDOR; see find-broken-object-level-authorization.
license: MIT
metadata:
  subcategory: identity
  technologies: rbac, abac, rebac, opa, cedar, openfga
  stage: design
  level: senior
  environment: backend service
  tools: policy engine, sql client
  outputs: permission catalogue, decision point, policy test matrix
  related: find-broken-object-level-authorization, prevent-privilege-escalation-paths, implement-row-level-multi-tenancy, implement-entitlements-and-plans, design-tamper-evident-audit-trails
  version: '1.0'
  provenance: original
---

# Model RBAC and ABAC authorization

End state: code asks "may this principal do this action on this resource" in one way, the answer defaults to no, and an administrator can find out why someone has access.

## Decisions

| Rules sound like | Model | Typical form |
|---|---|---|
| "Editors can publish" | RBAC | Role to permission table, scoped per tenant |
| "Managers approve expenses under 5,000 in their region" | ABAC | Policy over attributes (Cedar, OPA, or plain functions) |
| "Anyone the folder is shared with sees what is inside" | ReBAC | Relationship tuples (OpenFGA, SpiceDB) |

Most products need tenant-scoped RBAC plus one ownership rule, which is a few tables and one function. Adopt an engine when customers write policies, when several services must agree, or when access is inherited through a graph. A relationship store adds a synchronisation problem: each share must be written both there and in your database.

## Workflow

1. **Write the matrix first**: actions as `resource:verb`, principals including support staff, service accounts and anonymous. Settle the disputed cells with the product owner.
2. **Check permissions, never roles**: `can(user, "invoice:void", invoice)`. Then custom roles are data and need no release.
3. **Scope each assignment** as `(principal, role, tenant or resource)`. A global role column cannot express "admin here, viewer there".
4. **Split enforcement in two.** Middleware does the coarse check, "may call this endpoint at all". The service layer does the resource check, after loading the object and before using it.
5. **Derive list filters from the same rule.** Options: SQL predicates generated from policy, OPA partial evaluation, or asking the engine for object ids. Checking each row after the query breaks page sizes and leaks counts.
6. **Bound staleness.** State how long a removed permission may linger in caches and tokens, and bypass the cache for high-risk actions.
7. **Log decisions** with principal, action, resource, outcome and the determining rule.

## Pitfalls

- **Undefined is not false in OPA.** Without `default allow := false`, the REST API answers 200 with no `result` key, and a client that reads it loosely may proceed. Treat anything but an explicit `true` as a denial.
- **Cedar skips policies that error.** If a `forbid` reads a missing attribute, it drops out and a `permit` can win. Validate policies against a schema and alert on errors in the decision diagnostics.
- **Role explosion** (`editor_emea_readonly_finance`) shows that an attribute has been encoded in a name. Move region or department into a condition.
- **Escalation through the admin screen.** Someone who may assign roles can grant one stronger than their own. Require that granted permissions are a subset of the granter's.
- **Revoke then write races.** Remove a person from a folder, then add a secret file: a stale replica can evaluate the new file with the old membership. Zanzibar's consistency tokens exist for this, so use your engine's equivalent on such reads.
- **Hidden buttons counted as control.** The user interface may consume the decision but never makes it.
- **Superuser bypass inside `can()`** makes support access invisible. Model it as a time-limited grant with an audit entry.

## Verify

- Generate a test per matrix cell, including denials. Deleting any one rule makes at least one test fail.
- For random users, the set returned by each list endpoint equals the set of ids whose detail check passes.
- Stop the policy engine. Requests are denied, and the alert distinguishes an outage from ordinary denials.
- Remove a role and measure the time to the first refusal, across every service.

## References

- [NIST SP 800-162: guide to attribute based access control](https://csrc.nist.gov/pubs/sp/800/162/upd2/final)
- [Zanzibar: Google's consistent, global authorization system](https://research.google/pubs/zanzibar-googles-consistent-global-authorization-system/)
- [Cedar: how authorization decisions are made](https://docs.cedarpolicy.com/auth/authorization.html)
- [OPA: integrating and undefined decisions](https://www.openpolicyagent.org/docs/integration)
