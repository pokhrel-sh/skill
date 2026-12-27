---
name: build-shopping-cart-and-checkout
description: Build a cart and checkout that reprices on the server, merges guest carts, creates one order per payment and recovers when the browser disappears. Use when customers are charged without an order, double clicks create two orders, prices change between cart and payment, or guest items vanish at login. Not for stock holds; see prevent-inventory-overselling. Not for discount logic; see build-pricing-and-promotion-engine.
license: MIT
metadata:
  subcategory: commerce
  technologies: any
  stage: implement
  level: mid
  environment: commerce application
  tools: payment provider test mode
  outputs: cart model, checkout state machine, recovery job
  related: prevent-inventory-overselling, build-pricing-and-promotion-engine, integrate-payment-provider-safely, implement-idempotency-keys, calculate-sales-tax-and-vat
  version: '1.0'
  provenance: original
---

# Build a shopping cart and checkout

End state: each successful charge maps to exactly one order even if the customer closes the tab, and the amount charged equals the total last shown.

## Workflow

1. **Store intent in the cart, not prices.** Keep variant ID, quantity and customisation. Compute prices on read, and return notices when something changed since the last view.
2. **Version the cart.** Each mutation increments `version`; checkout submits the version it displayed. On mismatch, show the new total instead of charging.
3. **Freeze a checkout snapshot** when the customer starts paying: lines, discounts, shipping, tax, total, currency and address. Everything afterwards reads the snapshot.
4. **Create a pending order before contacting the payment provider**, and put the order ID in the payment's metadata. A charge without an order becomes impossible to lose, because each payment names its order.
5. **Use one payment object per checkout**, updating its amount when the cart changes. A new one per page load leaves several payable sessions.
6. **Complete from the webhook, not from the redirect.** The return page only reads order status and polls briefly. Both paths call the same idempotent `complete_order`, guarded by a unique constraint on payment ID.
7. **Sweep.** Every few minutes list payments succeeded in the last day whose order is still pending, and complete them.

## Decisions

- **Guest and account carts at login:** when both hold the same variant, take the maximum quantity, not the sum; users read a sum as a bug. Keep the guest cart recoverable for a day.
- **Authorise then capture** if goods ship later or stock is uncertain. Card authorisations expire, typically after about a week, so long lead times need a new authorisation or capture at order.
- **Address before totals:** tax and shipping depend on it. Label earlier figures as estimates.
- **Express wallets** supply the final address late in their sheet. Recalculate in that callback, and reject unsupported regions there.

## Legal touchpoints

These vary by market and need local review. Two that change code: in the EU, Directive 2011/83/EU Article 8(2) requires the final button to state an obligation to pay unambiguously, so "Confirm" can leave the consumer unbound. In the US, the FTC's Mail, Internet, or Telephone Order rule (16 CFR Part 435) needs a reasonable basis for the promised shipping time, or for shipping within 30 days when none is stated, and gives the buyer a cancel option on delay.

## Pitfalls

- Disabling the button after a click does not stop a second tab, a retrying mobile client or a browser "resend form". Only a server-side key does.
- Accepting `unit_price` or `discount` from the client lets a buyer set their own total.
- A cart rate of near-zero conversion on one country is often a missing shipping method that yields an empty list and no message.
- Clearing the cart at redirect loses it when payment fails. Clear it on completion.
- Totals built from separately rounded pieces can differ by a cent from the provider's sum. Send the computed total and reconcile lines to it.

## Verify

- Pay in test mode and close the browser before the redirect. The order completes from the webhook.
- Drop the webhook as well; the sweep completes the order.
- Submit the same checkout five times in parallel; one order and one charge exist.
- Change a price in admin while a customer is on the payment step; the customer pays the shown total or is told about the change.
- Track daily the count of succeeded payments minus paid orders. It should be zero after the sweep interval.

## References

- [Stripe payment status updates and webhooks](https://docs.stripe.com/payments/payment-intents/verifying-status)
- [Directive 2011/83/EU on consumer rights](https://eur-lex.europa.eu/eli/dir/2011/83/oj/eng)
- [16 CFR Part 435](https://www.ecfr.gov/current/title-16/chapter-I/subchapter-D/part-435)
