---
name: implement-entitlements-and-plans
description: Decide what each customer may use through an entitlement layer that separates plans, add-ons, limits and overrides from application code. Use when code checks if plan equals pro, sales needs custom deals, a downgrade leaves customers over their limit, or parallel requests exceed a quota. Not for charging money; see build-subscription-billing. Not for release toggles; see manage-feature-flag-lifecycle.
license: MIT
metadata:
  subcategory: platforms
  technologies: any, stripe
  stage: design
  level: mid
  environment: saas backend
  tools: none
  outputs: entitlement schema, check api, downgrade policy
  related: build-subscription-billing, manage-feature-flag-lifecycle, implement-distributed-rate-limiting, build-enterprise-saas-tenancy-and-provisioning, model-rbac-and-abac-authorization
  version: '1.0'
  provenance: original
---

# Implement entitlements and plans

End state: application code asks one question, "may this account use X, and how much?", and a new plan or custom deal needs data changes only.

## Workflow

1. **List features as stable keys**, for instance `sso`, `seats`, `api_calls_per_month`, `retention_days`. Give each a type: boolean, limit, metered or configuration value.
2. **Resolve in fixed order** and record which source won: account override, then contract, add-ons, plan version, default. For limits, state whether add-ons replace or sum.
3. **Version plans.** Editing "Pro" in place changes a promise to existing customers. New version for new customers; move the old ones on purpose.
4. **Give overrides an owner, reason and expiry.** Otherwise a trial extension from two years ago is permanent.
5. **Expose two calls:** `check(account, key)` for gates and `consume(account, key, amount)` for quotas. Return the reason and the current limit, so the interface can explain and offer an upgrade.
6. **Enforce on the server at the point of effect,** including background jobs, API, imports and webhooks. Hiding a button is presentation.
7. **Migrate in shadow:** run the old `plan ==` checks next to the new resolver, log mismatches until none remain, then delete the old ones.

## Decisions

| Question | Rule |
|---|---|
| Hard or soft limit? | Hard if it costs you money per unit or protects others; soft with notice when blocking would stop the customer's own business |
| Entitlement service unavailable? | Serve the last known value for paid features; refuse expensive metered actions beyond a small allowance |
| Seats or usage count? | Count from the source table within the transaction for small limits; use a counter with reconciliation for high-volume usage |
| Permission or entitlement? | Entitlement is what the account bought, permission is what the person may do. Both must pass |

## Downgrades

Decide per feature before launch what happens when existing use exceeds the new limit. Typical choices: keep data readable but block creation; let the customer pick which projects stay active; apply at period end with a preview of what will be lost. Never delete at downgrade. A failed card can produce one by accident, and recovery must restore everything.

## Pitfalls

- **Check then act races.** Two parallel invites both see 9 of 10 seats. Consume with a conditional update, or lock the account row.
- Webhook-driven access is delayed. After checkout, the customer returns to the page before the event arrives and still sees the paywall. Query the billing provider on return.
- In Stripe, `entitlements.active_entitlement_summary.updated` contains at most 10 entitlements; fetch the complete list from its URL if there may be more.
- Caching per account with a long lifetime makes upgrades feel broken. Invalidate on change, and keep the lifetime short as a backstop.
- "Monthly" quota: calendar month, billing period or rolling 30 days? Three teams will assume three answers.
- Unlimited represented as `999999` eventually shows up in the interface. Use an explicit null meaning unlimited, and distinguish it from "not included".

## Verify

- Table-driven tests: for each plan version and add-on, the expected value for each key.
- Send 50 parallel invites at a limit of 10 and count memberships.
- Downgrade an account that is over every limit, then upgrade it again; all data is present and usable.
- Search the code base for plan names outside the resolver. A CI check should keep the result at zero.
- Report overrides that expire within 30 days and those with none.

## References

- [Stripe entitlements](https://docs.stripe.com/billing/entitlements)
- [PostgreSQL row locking](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS)
