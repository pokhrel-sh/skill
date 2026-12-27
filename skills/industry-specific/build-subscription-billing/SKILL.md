---
name: build-subscription-billing
description: Implement recurring billing with renewals, proration, dunning, usage charges and cancellation on Stripe or an in-house engine. Use when upgrades credit customers for money they never paid, renewals drift off the 31st, webhooks arrive out of order, or failed cards churn users. Not for which features a plan unlocks; see implement-entitlements-and-plans.
license: MIT
metadata:
  subcategory: fintech
  technologies: stripe, any
  stage: implement
  level: senior
  environment: saas backend
  tools: stripe test clocks
  outputs: subscription state machine, proration policy, dunning schedule
  related: implement-entitlements-and-plans, integrate-payment-provider-safely, receive-and-verify-webhooks, calculate-sales-tax-and-vat, handle-time-zones-and-calendars-correctly
  version: '1.0'
  provenance: original
---

# Build subscription billing

End state: invoices are reproducible from the subscription's change history, access follows a documented state, and every edge date has a test.

## Workflow

1. **Split four records:** price version (immutable), subscription (what is agreed), invoice (what is owed), payment (what was collected). Changing a price creates a version; existing subscribers keep theirs until you migrate them deliberately.
2. **Store a billing anchor, not the last invoice date.** Compute period N from the anchor. Adding a month to 31 January gives 28 February, and adding a month to that gives 28 March for ever. Stripe computes from the anchor: 31 January bills 28 February, then 31 March.
3. **Write the change policy as a table:** upgrade, downgrade, quantity up, quantity down, interval change; for each, whether it applies now or at renewal and what is prorated. Upgrade now, downgrade at period end is the common choice because it avoids refunds.
4. **Preview before charging.** Quote the customer from an invoice preview, then pass the same `proration_date` when applying. Stripe prorates to the second by default, so a later timestamp changes the amount.
5. **Treat webhooks as hints.** On each event, fetch the current subscription and overwrite local state. Delivery order is not guaranteed, and applying `updated` after `deleted` resurrects access.
6. **Design dunning:** retry times, emails, the grace period, and the final state. Distinguish `past_due` (keep access, prompt) from `unpaid` or `canceled` (restrict).
7. **Close usage late.** Accept metered events for a grace window after period end, key them by event ID, and define where stragglers go: normally the next invoice, labelled with their period.

## Pitfalls

- **Upgrade with an unpaid invoice.** Stripe assumes earlier invoices will be paid, so a proration credits unused time the customer never paid for. When the latest invoice is unpaid, set `proration_behavior=none`, bill the new plan explicitly, and void the old invoice so the customer cannot pay both.
- `proration_behavior=create_prorations` adds items to the next invoice. Customers upgrading mid-cycle pay nothing now. Use `always_invoice` to charge immediately.
- Free-trial fraud and failed first payments look alike in churn charts. Track `incomplete` separately.
- Migrating the billing provider while cards sit in the old vault requires a provider-to-provider token transfer. Schedule it first, because it has the longest lead time.

## Compliance

US: the FTC's 2024 "click-to-cancel" amendments were vacated by the Eighth Circuit in July 2025, and a new rulemaking opened in March 2026. That did not remove the duty: ROSCA (15 U.S.C. 8403) still requires clear disclosure, express informed consent and a simple way to stop recurring charges online, and state laws such as California's Automatic Renewal Law (Business and Professions Code 17600 onward) add notice and cancellation terms. EU and UK rules differ. Have counsel approve sign-up, reminder and cancellation screens.

## Verify

- With Stripe test clocks, advance a subscription created on 31 January through a leap and a non-leap February.
- Upgrade twice in one day, then downgrade; the sum of invoice lines equals a hand calculation.
- Deliver the test webhook set in reverse order and twice; final state is identical.
- Fail a renewal and walk every dunning step, including recovery on the last retry.
- Cancel as a real user would, counting screens, and confirm that no later invoice is created.

## References

- [Stripe prorations](https://docs.stripe.com/billing/subscriptions/prorations)
- [Stripe billing cycle anchor](https://docs.stripe.com/billing/subscriptions/billing-cycle)
- [Stripe test clocks](https://docs.stripe.com/billing/testing/test-clocks)
- [15 U.S.C. 8403, negative option marketing online](https://www.law.cornell.edu/uscode/text/15/8403)
