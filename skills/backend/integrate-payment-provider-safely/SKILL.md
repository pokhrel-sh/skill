---
name: integrate-payment-provider-safely
description: Take card payments through a provider such as Stripe without double charges, lost orders or drifting balances. Use when a timeout leaves a charge in an unknown state, when customers are billed twice, when orders depend on the browser returning, when retrying keeps returning the same 500, or when finance cannot match payouts. Not for internal bookkeeping; see build-double-entry-ledger.
license: MIT
metadata:
  subcategory: capabilities
  technologies: stripe, any
  stage: implement
  level: senior
  environment: backend service
  tools: stripe cli
  outputs: payment state machine, idempotent charge flow, webhook handling, reconciliation job
  related: receive-and-verify-webhooks, implement-idempotency-keys, build-double-entry-ledger, handle-money-and-decimal-arithmetic, model-state-machines-explicitly
  version: '1.0'
  provenance: original
---

# Integrate a payment provider safely

End state: each purchase intent leads to at most one successful charge, every unknown outcome is resolved by asking the provider, and a daily job proves that both sides agree.

## Workflow

1. **Keep card data off your servers** by using the provider's hosted page or fields. This decides your PCI DSS scope, so confirm the resulting self-assessment type with your acquirer.
2. **Write the payment row before calling out**: order, amount in minor units, currency, state `created`, and an idempotency key generated *now*. A key generated inside the HTTP call changes on each retry and protects nothing. Allow only one open payment per order with a partial unique index.
3. **Commit, then call the provider** outside any database transaction, with that key.
4. **Treat a timeout as unknown and not as failed.** Retry with the same key and the same parameters, or retrieve the object. Never offer "try again" with a new key until the first outcome is known.
5. **Let webhooks drive fulfilment.** The browser redirect is a user-interface hint: people close tabs, and bank authentication can finish much later. The return page reads your own state.
6. **Apply transitions with a guard**, for example `UPDATE payments SET state = 'succeeded' WHERE id = $1 AND state IN ('created', 'processing')`. Events may arrive in any order; when in doubt, fetch the current object and store that.
7. **Reconcile every day** from the provider's balance transactions or payout reports to your ledger, covering fees, refunds and disputes. Unmatched items on either side open a ticket.

## Decisions

- **Capture now or later?** Authorise first if you may cancel before shipping. Authorisations expire on the network's schedule: on Stripe most online holds last seven days, but a merchant-initiated Visa hold lasts under five. Read `capture_before` on the charge, and drive a job and an alert from it.
- **Snapshot or fetch?** Use the event only as a signal and retrieve the object if you have several event types changing the same payment.

## Pitfalls

- **Stripe API v1 replays stored 500 responses** for the same key. Retrying therefore returns the same error while the charge may exist. Look the object up, or wait for its webhook, before using another key.
- **v1 keys can be removed after 24 hours**, so a queue that retries on day two charges again. v2 endpoints keep them for 30 days.
- **Two distinct events can describe one change.** De-duplicate on the object ID plus event type as well as on the event ID.
- **Do not order by an event's `created` field.** It has one-second resolution.
- **Minor units are not always hundredths.** JPY has none, some currencies have three decimals, and the provider's rules may differ from ISO 4217 (Stripe expects ISK as two-decimal).
- **A refund can fail days later**, returning money to your balance. Model it as its own state machine and listen for the failure event.
- **Upgrading the account's API version** changes webhook payloads. Pin the version per endpoint and upgrade it with code.
- **Test and live objects mixed** in one table give very confusing support cases. Store the mode.

## Verify

- Drop the network after sending the request but before reading the response. After recovery there is one charge, and the order is fulfilled.
- Double-click the pay button and submit from two tabs; one payment succeeds.
- Close the browser during 3-D Secure, finish on the phone, and check that fulfilment happens from the webhook.
- Deliver `succeeded` before `processing` with `stripe trigger` or stored fixtures; state never moves backwards.
- Delete one local row in staging; the reconciliation job reports it.

## References

- [Stripe low-level error handling](https://docs.stripe.com/error-low-level)
- [Stripe idempotent requests](https://docs.stripe.com/api/idempotent_requests)
- [Stripe webhooks](https://docs.stripe.com/webhooks)
- [Stripe currencies and minor units](https://docs.stripe.com/currencies)
