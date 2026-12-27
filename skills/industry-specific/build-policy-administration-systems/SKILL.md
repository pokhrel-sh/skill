---
name: build-policy-administration-systems
description: Model insurance policies as bitemporal, transaction-based records covering quotes, binding, endorsements, cancellation, reinstatement and renewal. Use when a backdated endorsement corrupts later changes, claims cannot tell what cover existed on the date of loss, or earned premium does not tie to written premium. Not for computing the premium itself; see build-insurance-rating-engines.
license: MIT
metadata:
  subcategory: insurance
  technologies: sql
  stage: design
  level: senior
  environment: insurance backend
  tools: none
  outputs: policy transaction model, out-of-sequence handling, premium accounting rules
  related: build-insurance-rating-engines, model-temporal-and-bitemporal-data, model-state-machines-explicitly, build-double-entry-ledger, implement-event-sourcing
  version: '1.0'
  provenance: original
---

# Build policy administration systems

End state: for any policy you can answer two separate questions: what cover applied on date X, and what did we believe on date Y that cover was.

Cancellation notice periods, refund methods, form wording and renewal notices are set by each US state's insurance law (and by national law elsewhere). Treat them as reviewed configuration by jurisdiction and line of business, signed off by compliance. Data standards such as ACORD are member-licensed; get them through your organisation.

## Workflow

1. **Separate policy, term and transaction.** A renewal is a new term, not an edited one. Claims, premium and documents attach to a term.
2. **Record each change as a transaction** with type, effective date, processed date, premium change and the full resulting coverage snapshot or a delta that rebuilds it. Allowed types: new business, endorsement, cancellation, reinstatement, renewal, non-renewal, audit.
3. **Make a bound transaction immutable.** Quotes are mutable drafts with an expiry; binding freezes inputs, rating result, form list and document versions together.
4. **Handle out-of-sequence endorsements explicitly.** When a change effective 1 March is entered after one effective 1 June:
   1. Reverse the June transaction (offset).
   2. Apply the March change to the state as of 1 March.
   3. Reapply June on top (onset), and re-rate it.
   4. Send conflicts, such as June editing a vehicle that March removes, to an underwriter.
5. **Derive premium accounting from transactions.** Written premium posts on the later of processed and effective date in many ledgers; earned premium accrues daily across the term. Agree the convention with finance before coding.
6. **Give claims a point-in-time query** that takes date of loss and, separately, the as-known date.

## Decisions

- **Cancellation method:** flat (from inception, full refund), pro rata (unused days) or short rate (unused less a penalty). Who cancelled and the jurisdiction determine which are permitted. Store the method on the transaction.
- **Snapshot or delta:** snapshots cost storage but make date-of-loss reads trivial and survive rule changes. Prefer them unless a policy holds thousands of insured items.
- **Reinstatement with or without lapse:** a lapse leaves a real coverage gap, so it must be a visible interval, not a status flag.

## Pitfalls

- Effective time matters. Many policies start at 12:01 a.m. at the insured's address, so a UTC date turns an evening loss into the wrong day. Store the local date, time and zone.
- Deleting a driver by removing the row destroys the evidence that they were covered in April. End-date the item.
- Pro rata across a leap-year term divides by 366, and the filed manual may prescribe a rounding or factor table that differs from day count.
- Regenerating an old declaration page from current templates changes a legal document. Store the rendered file with its hash.
- Billing and policy status drift: a returned payment after a cancellation notice does not itself reinstate cover. Drive both from one transaction.

## Verify

- Property test: apply a random set of endorsements in every entry order; final coverage by effective date is identical, or routed to conflict.
- Written premium for a term equals the sum of transaction premiums, and earned plus unearned equals written on every day of it.
- Query a loss one minute before and one minute after a mid-term change.
- Cancel and reinstate with a lapse, then confirm that a claim inside the gap returns no cover.

## References

- [NAIC model laws, regulations and guidelines](https://content.naic.org/model-laws)
- [NAIC directory of state insurance departments](https://content.naic.org/state-insurance-departments)
- [PostgreSQL range types for effective periods](https://www.postgresql.org/docs/current/rangetypes.html)
