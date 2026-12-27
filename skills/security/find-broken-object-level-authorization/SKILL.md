---
name: find-broken-object-level-authorization
description: Find and fix IDOR and broken object-level authorization by replaying each endpoint as a second user and scoping queries to the caller. Use when changing an ID in a URL returns someone else's record, a bug bounty report mentions IDOR or BOLA, tenants share tables, or authorization is checked only at login or route level. Not for designing the role model; see model-rbac-and-abac-authorization.
license: MIT
metadata:
  subcategory: access
  technologies: http, graphql, sql
  stage: test
  level: mid
  environment: backend service
  tools: http client, pytest
  outputs: endpoint access matrix, scoped queries, cross-tenant test suite
  related: model-rbac-and-abac-authorization, implement-row-level-multi-tenancy, prevent-privilege-escalation-paths, write-security-regression-tests, implement-postgresql-row-level-security
  version: '1.0'
  provenance: original
---

# Find broken object-level authorization

End state: every operation that takes an object reference has been exercised by an actor who should not have it, and the fix sits in the query, not in the controller's good intentions.

## Discover

- Generate the endpoint list from the router or OpenAPI file, then diff it with access logs. Undocumented and legacy versions (`/v1/` beside `/v2/`) are where checks are missing.
- Mark each place an identifier enters: path, query, JSON body, header, GraphQL `node(id:)`, WebSocket subscribe message, signed-URL request, background-job argument, file key.
- Read the data layer for lookups by primary key alone: `findById`, `get(pk=`, `WHERE id = $1`.

## Workflow

1. **Create two tenants with two users each**, one of them a low-privilege role, on an environment you are authorised to test. Seed one object of every type per tenant.
2. **Record tenant A's normal traffic**, then replay each request with B's session and A's IDs, and again with no session.
3. **Judge by effect, not status.** A 200 with an empty list is fine; a 403 after the update already committed is a finding. Re-read the object as A after each write attempt.
4. **Test relations, not only roots**: `/projects/B_PROJECT/files/A_FILE` passes when only the parent is checked. Try reassigning ownership through a body field such as `account_id`.
5. **Fix by scoping the lookup** so that a forgotten check returns nothing:

   ```sql
   SELECT * FROM invoices
   WHERE id = $1 AND tenant_id = $2;
   ```

   Take `$2` from the verified session, never from the request.
6. **Make the safe path the only path**: a repository that requires an actor argument, with row-level security beneath it as a backstop.
7. **Convert the replay into a permanent suite** that fails when a new route has no entry in the matrix.

## Decisions

- Return 404 when the caller may not know the object exists; 403 when it is visible to them but the action is not allowed. Apply one rule throughout, or the difference confirms valid IDs.
- Found one instance in production: search logs for sessions touching objects of more than one tenant before announcing the fix, since that decides whether it is also an incident.

## Pitfalls

- **UUIDs are not authorization.** They leak through referrers, shared exports, emails and other endpoints that list them.
- **Scanners rarely find this**, because the response is a well-formed 200. It takes two identities and knowledge of ownership.
- **Batch endpoints** check the first ID or none. Send a mix of owned and foreign IDs.
- **GraphQL resolvers** authorise the top-level field while nested edges walk to other tenants' records.
- **Asynchronous exports** run as a system user; capture the requesting actor in the job and check again at download.
- **Support and admin tools** reuse customer endpoints with a bypass flag that sometimes comes from the client.

## Verify

- Coverage is measurable: number of routes with an object reference versus number in the matrix, with the gap listed.
- Remove the tenant condition from one query on a branch; at least one test fails for that route.
- Production alert: one principal receiving many not-found or forbidden results over distinct IDs in a short window.

## References

- [OWASP API1:2023 broken object level authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/)
- [OWASP authorization cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP IDOR prevention cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html)
