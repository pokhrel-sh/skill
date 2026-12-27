---
name: reconcile-financial-transactions
description: Match internal records against bank statements and processor settlement files, and drive every difference to an explained resolution. Use when payouts do not equal the sum of orders, finance reports unexplained breaks, a settlement file arrives net of fees, or month-end close needs manual spreadsheets. Not for designing the internal books; see build-double-entry-ledger.
license: MIT
metadata:
  subcategory: fintech
  technologies: sql, iso 20022
  stage: operate
  level: senior
  environment: backend service
  tools: sql client
  outputs: matching rules, break queue, control totals
  related: build-double-entry-ledger, integrate-payment-provider-safely, handle-time-zones-and-calendars-correctly, build-marketplace-payouts, design-idempotent-batch-pipelines
  version: '1.0'
  provenance: original
---

# Reconcile financial transactions

End state: each external line is matched, or sits in a break queue with a category, an owner and an age, and the totals prove no line was dropped.

## Workflow

1. **Draw the three-way chain first:** internal ledger, processor transaction report, bank statement. Orders never match bank credits directly, because one bank credit is a payout covering many charges minus fees, refunds, disputes and reserves. Reconcile ledger to processor per transaction, then processor payout to bank per payout.
2. **Load raw files immutably** with file hash, sequence number and received time. Before matching, check that opening balance plus the sum of lines equals closing balance, and that this opening balance equals the previous file's closing balance. That second check catches a missing day.
3. **Normalise** currency, sign convention, value date, booking date and references into one staging shape. Retain the original line.
4. **Match in descending confidence**, removing matched lines after each tier:
   1. Exact provider ID plus amount and currency.
   2. Your own reference (`EndToEndId` in ISO 20022, order reference at a card processor).
   3. Amount, currency and counterparty inside a date window.
   4. Grouped one-to-many by a batch or payout ID.
5. **Classify leftovers:** timing, fee, FX rounding, duplicate, missing internally, missing externally, wrong amount. Only `timing` may resolve itself, and only until its deadline.
6. **Resolve by posting to the ledger**, never by editing either side. A fee break ends as a fee entry; an unidentified credit goes to a suspense account.

## Decisions

- **Date window:** derive it from observed settlement lag per rail. Card settlement in business days across a holiday weekend defeats a fixed three-day window.
- **Tolerance:** zero for same-currency lines. Allow a tolerance only on FX lines and post the difference to an FX account, so accepted differences stay visible.
- **Automatic versus manual:** auto-accept tiers 1, 2 and 4. Tier 3 goes automatic only when exactly one candidate exists on both sides.

## Pitfalls

- **Subset-sum matching looks clever and lies.** With a few dozen small amounts, many combinations hit a given total by chance. Never group lines without a shared batch identifier.
- `EndToEndId` can be the literal `NOTPROVIDED`. Treating it as a key joins unrelated payments.
- A processor's reporting day may be UTC or the account's time zone while the bank uses a local cutoff. A constant break around midnight that reverses the next day is a boundary error, not missing money.
- "Matched" is not final. An ACH debit can be returned after it settled: under the Nacha rules (US), an unauthorised consumer debit can come back up to 60 calendar days later. Reopen the item with a reversal.
- Count-based dashboards hide risk. A 99.9% match rate can still leave the largest amounts open, so report break value by age as well.

## Verify

- Matched value plus open breaks equals total file value, per currency and per file, to the minor unit.
- Drop one statement day in a test environment; the balance-continuity check must stop the run.
- Load the same file twice and confirm no line is staged twice.
- Seed a duplicate charge, a missing payout and a one-cent fee change; each lands in the correct category.
- Alert when the suspense account is non-zero beyond an agreed number of days.

## References

- [ISO 20022 message catalogue, including camt.053 statements](https://www.iso20022.org/iso-20022-message-definitions)
- [Stripe payout reconciliation report](https://docs.stripe.com/reports/payout-reconciliation)
