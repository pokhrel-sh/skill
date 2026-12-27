---
name: design-backend-for-frontend
description: Design a per-client backend that aggregates, trims and secures calls for one frontend, with rules for ownership, partial failure and token handling. Use when a mobile screen makes many round trips, when web and mobile fight over one API's shape, when tokens sit in browser storage, or when a shared gateway fills with client-specific logic. Not for shared edge concerns such as rate limits; see design-api-gateway-layer.
license: MIT
metadata:
  subcategory: styles
  technologies: nodejs, graphql, oauth, http
  stage: design
  level: senior
  environment: web and mobile backend
  tools: http tracing
  outputs: BFF scope, aggregation contract, failure policy, session design
  related: design-api-gateway-layer, prevent-graphql-n-plus-one-and-abuse, implement-session-management, propagate-timeouts-and-deadlines, configure-cors-correctly
  version: '1.0'
  provenance: original
---

# Design a backend for frontend

End state: one screen costs one or two round trips, the team that ships the client also ships its backend, and a slow optional dependency removes a panel instead of the page.

## Decisions

| Situation | Choice |
|---|---|
| One client, or clients wanting the same data | No BFF. Improve the API |
| Same data, different field selection | Field selection or GraphQL on the shared API |
| Different flows, release cadence or auth model per client | One BFF per client *experience*. iOS and Android usually share one |
| Browser app needing OAuth tokens | BFF that holds tokens server-side and issues a cookie |
| No frontend team able to run a service on call | Not yet. A BFF owned by a separate backend team becomes a ticket queue |

## Workflow

1. **Record the waterfall** for the three heaviest screens on a throttled connection. Count sequential hops, not requests; parallel calls over HTTP/2 to one origin are cheap, chains are not. If there are no chains, the gain will be small.
2. **Limit its job** to aggregation, shaping, session and client-version adaptation. A rule that would be needed again by another client (price, eligibility, stock) belongs downstream. Two BFFs computing a discount will disagree within a quarter.
3. **Classify each dependency of a screen** as required or optional, and give each a deadline shorter than the whole. Fan-out amplifies the tail: ten parallel calls that are each slow 1% of the time make 9.6% of screens slow.
4. **Define a partial response** in the contract so clients must handle it.

   ```json
   {
     "order": { "id": "o_19", "status": "shipped" },
     "recommendations": null,
     "unavailable": [{ "part": "recommendations", "retryable": true }]
   }
   ```

   Return 200 when required parts are present. Do not cache a degraded body for as long as a full one.
5. **For browsers, keep tokens out of JavaScript.** The BFF runs the code flow, stores tokens in its session, and sets an `HttpOnly; Secure; SameSite` cookie with the `__Host-` prefix. Moving from bearer header to cookie reintroduces CSRF, so require a custom request header or a token on state-changing calls.
6. **Support old clients deliberately.** Mobile binaries live for years. Send app version on every call, log usage per version, and set a removal threshold (for example under 1% of weekly users) before deleting a field.

## Pitfalls

- **Generic proxy routes** (`/api/*` straight through) expose internal services under the user's session and defeat the reason for having a contract.
- **Forwarding the user's identity as a plain header.** Downstream services must receive a verifiable token or a signed internal one; otherwise anything inside the network can impersonate anyone.
- **Refresh token races.** Parallel requests refresh together, and with rotation the provider sees reuse and revokes the session. Serialise refresh per session.
- **Caching personalised responses at the CDN** because the BFF copied a downstream `Cache-Control: public`. Set the header explicitly.
- **Shared code between BFFs** grows back into the monolithic API. Share types and clients, not orchestration.

## Verify

- Measure screen time to interactive at p75 on real devices before and after. Request count falling while time stays flat means the chain merely moved.
- Block each optional dependency in staging. The screen renders, and p95 does not exceed the optional deadline.
- Inspect browser storage and the network panel for tokens. There should be none.
- Look at recent BFF pull requests: if most were not made by the client's team, revisit ownership.

## References

- [Azure Architecture Center: Backends for Frontends](https://learn.microsoft.com/en-us/azure/architecture/patterns/backends-for-frontends)
- [OAuth 2.0 for Browser-Based Applications](https://datatracker.ietf.org/doc/html/draft-ietf-oauth-browser-based-apps)
- [The Tail at Scale](https://research.google/pubs/the-tail-at-scale/)
