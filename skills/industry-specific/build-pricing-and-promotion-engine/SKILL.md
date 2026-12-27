---
name: build-pricing-and-promotion-engine
description: Build pricing and discount logic with explicit stacking order, per-line allocation, coupon limits and explainable totals. Use when two coupons combine into a free order, refunds return more than was paid, limited codes are over-redeemed, or a sale shown in the EU needs a 30-day reference price. Not for tax; see calculate-sales-tax-and-vat. Not for recurring plan changes; see build-subscription-billing.
license: MIT
metadata:
  subcategory: commerce
  technologies: any
  stage: design
  level: senior
  environment: commerce backend
  tools: property-based testing library
  outputs: rule model, evaluation pipeline, price trace, redemption guard
  related: build-shopping-cart-and-checkout, calculate-sales-tax-and-vat, handle-money-and-decimal-arithmetic, build-rules-engines, write-property-based-tests
  version: '1.0'
  provenance: original
---

# Build a pricing and promotion engine

End state: given a cart, customer, channel and instant, the engine returns a deterministic total plus a trace explaining each cent, and that trace drives refunds.

## Workflow

1. **Write the order of operations down and version it.** A workable default: base price, customer or contract price, quantity breaks, item discounts, order discounts, shipping discounts, then tax. Percentages do not commute with fixed amounts: 100 less 10% less 10 is 80, the reverse is 81.
2. **Make evaluation a pure function** of inputs including `now`. No clock reads, no database calls inside. That permits replay, previews of next week's campaign and property tests.
3. **Model a promotion as four parts:** eligibility, target lines, effect, and limits. Add `priority`, `exclusive_group` and a budget cap.
4. **Resolve conflicts by group.** Within an exclusive group choose the one best for the customer, or the highest priority; across groups, stack in priority order. Avoid searching all combinations: cost grows exponentially with a wallet of coupons.
5. **Allocate order-level discounts to lines** in proportion to line value, distributing leftover cents by largest remainder. Persist the allocation on the order.
6. **Refund from the allocation**, not from list price. For "buy 3 pay 2", decide whether a partial return revokes the deal, and state it in the terms.
7. **Guard limited codes** with a conditional increment in the transaction that places the order: `UPDATE coupon SET used = used + 1 WHERE id = $1 AND used < max_uses`. Add a unique constraint on coupon and customer for one-per-person offers.

## Decisions

- **When to count a redemption:** at order placement, with release on cancellation. Counting at cart time lets anyone exhaust a campaign.
- **Floor:** define a minimum line price or margin and apply it after all discounts, recording how much was clipped.
- **Rules as code or data:** keep a small set of effect types in code, parameterised by data. A free-form expression language given to marketing becomes an untested programming language.

## EU reference prices

Article 6a of Directive 98/6/EC requires a price reduction announcement to show the prior price: the lowest applied by the trader in at least the 30 days before the reduction. In case C-330/23 (Aldi Süd, September 2024) the Court of Justice held that the advertised percentage itself must be calculated from that price. Store an effective-dated history of prices actually offered, per market and channel, because current price tables cannot answer the question. Member states apply variations, for example on perishables; have local counsel confirm.

## Pitfalls

- Fixed-amount coupons in several currencies need an explicit amount per currency; converted ones become 9.37.
- A negative line caused by stacking may be offset by others in the total and go unnoticed. Assert non-negativity per line.
- Customer-specific pricing behind a shared cache shows one company's contract price to another. Include the price list in the cache key.
- Free gift lines at zero price break tax, customs value and returns. Allocate part of the discount to them.
- Campaign end at "midnight" needs a time zone and grace for customers already paying.

## Verify

- Property tests on random carts: total is never negative, line allocations sum to the order discount exactly, adding an eligible coupon never raises the price, and line order does not matter.
- Refund every line one at a time; refunds total what was paid.
- Send 200 parallel orders at a code limited to 50 and count 50 redemptions.
- Replay yesterday's orders through a changed rule set and review each difference before release.

## References

- [Commission guidance on Article 6a of the Price Indication Directive](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:52021XC1229(06))
- [Judgment in case C-330/23, Aldi Süd](https://eur-lex.europa.eu/eli/C/2024/6621/oj/eng)
