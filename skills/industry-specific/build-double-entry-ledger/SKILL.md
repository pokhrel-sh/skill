---
name: build-double-entry-ledger
description: Build an append-only double-entry ledger whose transactions always balance per currency and whose account balances survive concurrency. Use when balances drift from history, a wallet goes negative under parallel requests, code runs UPDATE accounts SET balance, or refunds and holds are hard to express. Not for matching the ledger against banks or processors; see reconcile-financial-transactions.
license: MIT
metadata:
  subcategory: fintech
  technologies: postgresql, sql
  stage: design
  level: senior
  environment: backend service
  tools: sql client
  outputs: ledger schema, posting function, invariant checks
  related: reconcile-financial-transactions, handle-money-and-decimal-arithmetic, implement-idempotency-keys, resolve-lock-contention, choose-transaction-isolation-levels
  version: '1.0'
  provenance: original
---

# Build a double-entry ledger

End state: every movement is an immutable transaction whose entries sum to zero in each currency, and any balance can be recomputed from entries at any past moment.

## Workflow

1. **List the accounts before the tables.** For each real flow (top-up, purchase, fee, refund, chargeback, payout) write the entries by hand. Money in flight needs its own clearing account, such as `card_clearing`. Without one, the gap between authorisation and settlement shows up as an unexplained imbalance.
2. **Store integer minor units with a currency** and one signed `amount` column. Keep the account's normal side (debit or credit) as metadata for display only.
3. **Enforce balance at commit**, not in application code:

   ```sql
   CREATE TABLE ledger_tx (
     id uuid PRIMARY KEY,
     idempotency_key text NOT NULL UNIQUE,
     effective_at timestamptz NOT NULL,
     posted_at timestamptz NOT NULL DEFAULT now()
   );
   CREATE TABLE ledger_entry (
     id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
     tx_id uuid NOT NULL REFERENCES ledger_tx(id),
     account_id bigint NOT NULL,
     currency char(3) NOT NULL,
     amount bigint NOT NULL CHECK (amount <> 0)
   );
   CREATE FUNCTION assert_balanced() RETURNS trigger LANGUAGE plpgsql AS $$
   DECLARE t uuid := CASE TG_TABLE_NAME WHEN 'ledger_tx' THEN (to_jsonb(NEW)->>'id')::uuid
                                        ELSE (to_jsonb(NEW)->>'tx_id')::uuid END;
   BEGIN
     IF NOT EXISTS (SELECT 1 FROM ledger_entry WHERE tx_id = t)
        OR EXISTS (SELECT 1 FROM ledger_entry WHERE tx_id = t
                   GROUP BY currency HAVING sum(amount) <> 0) THEN
       RAISE EXCEPTION 'unbalanced ledger transaction %', t;
     END IF;
     RETURN NULL;
   END $$;
   CREATE CONSTRAINT TRIGGER entry_balanced AFTER INSERT ON ledger_entry
     DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION assert_balanced();
   CREATE CONSTRAINT TRIGGER tx_balanced AFTER INSERT ON ledger_tx
     DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION assert_balanced();
   ```

   The second trigger matters: a transaction with no entries fires nothing on `ledger_entry`.
4. **Revoke UPDATE and DELETE** on both tables from the application role. Correct a mistake by posting a reversal that references the original.
5. **Maintain a cached balance row in the same database transaction** as the entries, updating accounts in ascending `account_id` order so two opposite transfers cannot deadlock.
6. **Guard overdrafts on that row**: `UPDATE balance SET available = available - $1 WHERE account_id = $2 AND available >= $1`, and treat zero rows updated as insufficient funds.

## Decisions

- **Holds:** model `pending` and `posted` separately. Available for a customer wallet is posted minus pending outflows; pending inflows do not count.
- **FX:** a conversion is two balanced legs joined through a trading account in each currency. The trading account's residue is your FX gain or loss, not an error.
- **Hot accounts:** a platform fee account touched by every sale serialises all sales. Skip its cached balance and aggregate it periodically, or split it into N sub-accounts. Keep the guarded path only for accounts that must not go negative.

## Pitfalls

- `SELECT sum(amount)` followed by an insert permits write skew at `READ COMMITTED` and at snapshot isolation. Two withdrawals each see enough money.
- Reports keyed on `posted_at` change nothing after month end; reports keyed on `effective_at` do when a late entry arrives. Close periods explicitly and post late items into the open one.
- Splitting an amount three ways loses a minor unit. Allocate the remainder deterministically in the posting function.

## Verify

- Insert a transaction with entries of 100 and -99: COMMIT fails, not the INSERT.
- Fire 50 parallel withdrawals of the full balance; exactly one succeeds.
- Nightly, compare each cached balance with `sum(amount)` and the whole ledger with zero per currency. Page on any difference.
- Replay the same idempotency key after a client timeout and confirm the original transaction is returned.

## References

- [PostgreSQL CREATE TRIGGER, constraint triggers](https://www.postgresql.org/docs/current/sql-createtrigger.html)
- [PostgreSQL transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
