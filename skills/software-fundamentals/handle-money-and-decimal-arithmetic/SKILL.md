---
name: handle-money-and-decimal-arithmetic
description: Represent, round, split and convert monetary amounts without losing or creating cents, across code, JSON, databases and payment providers. Use when totals are off by a penny, invoice lines do not sum to the tax, floats hold prices, refunds exceed charges after proration, or zero-decimal currencies are charged 100 times too much. Not for provider integration flow; see integrate-payment-provider-safely.
license: MIT
metadata:
  subcategory: design
  technologies: python, java, javascript, postgresql
  stage: implement
  level: mid
  environment: any
  tools: sql client
  outputs: money type, rounding policy, allocation function, reconciliation query
  related: integrate-payment-provider-safely, make-illegal-states-unrepresentable, write-property-based-tests, handle-time-zones-and-calendars-correctly
  version: '1.0'
  provenance: original
---

# Handle money and decimal arithmetic

End state: amounts always travel with their currency, rounding happens at named points under a documented rule, and splitting an amount gives parts that sum to it exactly.

## Workflow

1. **Choose the representation.** Integer minor units for amounts that are charged or stored. Decimal for unit prices, rates and intermediate results, which need more digits (cloud pricing of $0.0000125 is common).
2. **Make a `Money(amount, currency)` type** that refuses to add different currencies. Take the exponent from ISO 4217 data: JPY 0, USD 2, KWD 3. Never hard-code 100.
3. **Write the rounding policy**: where (per line or on the total), mode (half-up or half-even), and precision. Tax rules may dictate it per jurisdiction, so get finance to sign it.
4. **Round once, late.** Keep full precision through multiplication, then round at the documented point. Store the rounded result; do not recompute historical invoices with today's code.
5. **Allocate, do not divide.** Largest-remainder distribution keeps the sum exact:

   ```python
   def allocate(total: int, weights: list[int]) -> list[int]:
       whole = sum(weights)
       parts = [total * w // whole for w in weights]
       by_remainder = sorted(range(len(weights)), key=lambda i: -(total * weights[i] % whole))
       for i in by_remainder[: total - sum(parts)]:
           parts[i] += 1
       return parts

   assert allocate(100, [1, 1, 1]) == [34, 33, 33]
   ```

6. **Store** as `bigint` minor units or `numeric(19,4)`, with a currency column beside it. Avoid the PostgreSQL `money` type: its scale depends on the `lc_monetary` setting.
7. **Serialise as a string or an integer.** JSON numbers become doubles in many parsers.
8. **For conversion, save the rate, its source, its timestamp and both amounts.** Converting back never reproduces the original.

## Pitfalls

- **Rounding differs across your stack.** Python's `Decimal` context and `round()` use half-even; PostgreSQL `round(numeric)` rounds ties away from zero. An invoice checked in SQL can disagree with the application by a cent.
- **`toFixed` cannot repair a float.** `(1.005).toFixed(2)` returns `"1.00"`, since the stored value is just below 1.005; `4.35 * 100` is `434.99999999999994`, so truncating loses a cent.
- **`Decimal(1.1)` copies the binary error.** Construct from strings.
- **Java `BigDecimal.equals` compares scale**: `1.0` and `1.00` differ, which breaks sets and tests. Use `compareTo`, and pass a `RoundingMode` to `divide` or it throws on 1/3.
- **Provider exponents are not always ISO's.** Stripe treats ISK and UGX as two-decimal for compatibility although ISO lists zero, so 5 ISK is sent as `500`. Keep a per-provider table.
- **Partial refunds of prorated tax.** Compute the last refund as the remainder of what was charged, not by the formula again.
- **Negative amounts** round differently under floor, truncation and half-up. Decide whether a refund mirrors the charge exactly, and test it.
- **32-bit cents overflow** near 21.5 million units of a two-decimal currency.

## Verify

- Property test: for random totals and weights, parts sum to the total and differ from the exact share by under one unit.
- Reconcile nightly: `SELECT invoice_id FROM lines GROUP BY 1 HAVING sum(amount) <> ...` against the stored header returns no rows.
- Run the same 1,000 tie values through application and database rounding and compare.
- Test JPY, USD and KWD through checkout, refund and display.

## References

- [Python decimal module](https://docs.python.org/3/library/decimal.html)
- [PostgreSQL numeric types](https://www.postgresql.org/docs/current/datatype-numeric.html)
- [Stripe currencies and special cases](https://docs.stripe.com/currencies)
