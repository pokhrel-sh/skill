---
name: prevent-inventory-overselling
description: Keep stock promises correct under concurrent checkouts, reservations, multiple warehouses and external sales channels. Use when more units sell than exist, stock goes negative during a flash sale, abandoned carts lock inventory, or marketplace orders arrive for items already gone. Not for cart and payment sequencing; see build-shopping-cart-and-checkout.
license: MIT
metadata:
  subcategory: commerce
  technologies: sql, postgresql, redis
  stage: implement
  level: senior
  environment: commerce backend
  tools: load generator, sql client
  outputs: stock ledger, reservation flow, channel buffers, reconciliation job
  related: build-shopping-cart-and-checkout, resolve-lock-contention, design-product-catalog-and-variants, choose-transaction-isolation-levels, design-hot-key-and-celebrity-mitigation
  version: '1.0'
  provenance: original
---

# Prevent inventory overselling

End state: the sum of confirmed and held units never exceeds sellable stock, holds always end, and physical recounts correct the system through recorded adjustments.

## Discover

Find out which kind of oversell happened. Compare order times with stock at that moment:

- **Race:** two orders within milliseconds. Fix the reservation statement.
- **Channel lag:** the marketplace sold from a quantity pushed minutes ago. No database lock fixes that.
- **Phantom stock:** the system count was wrong before the sale, through damage, theft or a mis-scan. Fix counting.

## Workflow

1. **Keep three quantities per variant and location:** `on_hand`, `reserved`, `safety`. Available is derived, not stored independently.
2. **Reserve in one conditional statement** and treat zero affected rows as sold out:

   ```sql
   UPDATE stock
      SET reserved = reserved + :qty
    WHERE variant_id = :v AND location_id = :l
      AND on_hand - reserved - safety >= :qty
   RETURNING on_hand - reserved - safety AS left_over;
   ```

   Add `CHECK (reserved <= on_hand AND reserved >= 0)` as the last line of defence.
3. **Write a reservation row in the same transaction** with order ID, quantity, state and `expires_at`.
4. **Reserve when payment starts, not when the item enters the cart.** Cart-time holds let one visitor or a bot freeze stock at no cost.
5. **Release exactly once.** Move the row `held` to `released` with a conditional update, and decrement `reserved` only if that update changed a row. Expiry job and cancel button will run together.
6. **On shipment**, decrement `on_hand` and `reserved` together and append to a stock movement log.
7. **Recount** by posting an adjustment, never by overwriting `on_hand`; otherwise units reserved during the count are lost.

## Decisions

- **Multi-line orders:** lock rows in ascending variant order to avoid deadlocks, and choose all-or-nothing or partial fulfilment explicitly.
- **One very hot item:** row locking serialises buyers. Split its stock over N bucket rows, try a random bucket, then the others. Do this only when lock waits on that row dominate latency.
- **Redis counters** suit admission control in front of a drop. Keep the database as the authority, because failover can lose acknowledged decrements.
- **Channels:** publish `available - buffer`, with the buffer based on units sold per sync interval. When stock falls to the buffer, publish zero.

## Pitfalls

- `SELECT` available, check in code, then `UPDATE` is the usual race. Wrapping it in a transaction at `READ COMMITTED` does not help.
- **Late payment.** The hold expires at 15 minutes while a bank redirect completes at 16. Extend the hold when payment is initiated, and on late success try to re-reserve, refunding if that fails.
- Returned goods should not become available when the refund is issued; wait for inspection.
- Bundles sold beside their components need the reservation on components.
- A cached "in stock" badge is fine if checkout is authoritative; the reverse is not.

## Verify

- With 100 units, run 500 concurrent single-unit checkouts: exactly 100 succeed and `reserved` equals 100.
- Expire and cancel the same reservation simultaneously, 1,000 times; `reserved` returns to zero, never below.
- Continuously assert that `reserved` equals the sum of open reservation rows. Alert on drift.
- Kill the expiry worker for an hour and check that an alert on the oldest overdue hold fires.

## References

- [PostgreSQL explicit locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [PostgreSQL UPDATE with RETURNING](https://www.postgresql.org/docs/current/sql-update.html)
