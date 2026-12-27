---
name: build-marketplace-payouts
description: Split payments between a platform and its sellers, hold and release funds, recover refunds and disputes, and meet seller verification and tax reporting duties. Use when a seller was paid before a chargeback, transfers fail for insufficient balance, connected accounts go negative, or 1099-K and seller identity checks come up. Not for the buyer's payment alone; see integrate-payment-provider-safely.
license: MIT
metadata:
  subcategory: platforms
  technologies: stripe connect
  stage: design
  level: senior
  environment: marketplace backend
  tools: stripe test mode
  outputs: funds flow decision, payout state machine, reserve policy, reporting data
  related: integrate-payment-provider-safely, build-double-entry-ledger, reconcile-financial-transactions, build-kyc-and-aml-workflows, calculate-sales-tax-and-vat
  version: '1.0'
  provenance: original
---

# Build marketplace payouts

End state: for each order you can state who holds the money, who carries the loss and when the seller is paid, and the sum of seller balances matches the processor.

## Discover

Holding buyers' money for sellers may be money transmission in US states, or payment services in the EU and UK. Using a licensed provider's marketplace product is the usual way to avoid needing your own licence. Have payments counsel confirm the funds flow before building.

## Workflow

1. **Choose the charge type by loss bearer.** In Stripe Connect, disputes on destination charges and on separate charges and transfers are debited from the platform. Direct charges debit the connected account, but whoever is responsible for negative balances (`losses_collector` in Accounts v2) bears what cannot be collected.
2. **Keep an internal ledger per seller:** pending, available, reserved, paid. The processor's balance is what you reconcile against, not your record of who is owed what.
3. **Onboard before the first sale reaches release.** Read the account's outstanding requirements and future deadlines, since verification that lapses later pauses payouts.
4. **Tie the transfer to its charge.** With `source_transaction`, a transfer succeeds before the charge settles and waits for its funds. Without it, a transfer exceeding the available platform balance fails, and Stripe does not retry it.
5. **Release on an event, not at payment:** delivery confirmed plus a dispute-prone window. Vary it by seller age and category.
6. **Recover in order:** reverse the transfer, offset later sales, draw on the reserve, debit the bank account if allowed, then write off. Post each step to the ledger.
7. **Pay out in idempotent batches**, handle returned payouts, and freeze payouts when bank details change until the change has been confirmed through another channel.

## Decisions

- **Reserve:** rolling percentage for new sellers, fixed amount for those with long fulfilment. Derive it from observed refund and dispute lag: cover the 95th percentile, not the mean.
- **Contesting a dispute:** if you accept, reverse the transfer at once. If you fight, Stripe suggests waiting for the outcome, because sending funds back to a seller after a win can fail. Meanwhile block the equivalent amount from payout.
- **Fee on refunds:** state whether your commission is returned. Stripe does not automatically refund the application fee on disputes.

## Reporting and seller identity

- **US tax:** a third-party settlement organisation reports on Form 1099-K when payments for goods or services exceed $20,000 *and* 200 transactions, the threshold reinstated by 2025 legislation. States may set lower ones. Establish whether you or the processor files.
- **US INFORM Consumers Act (15 U.S.C. 45f):** sellers with 200 or more sales of new or unused consumer products and $5,000 or more in gross revenue, in a continuous 12-month period in the previous 24 months, must provide bank, tax and contact information within 10 days. The marketplace verifies within 10 days and suspends those who fail to supply it. Above $20,000 a year on the platform, some details are disclosed to consumers.
- **EU DAC7 (Directive (EU) 2021/514):** platforms report seller income annually to tax authorities. Collect tax identifiers and address at onboarding, since chasing them afterwards is miserable.

## Pitfalls

- Automatic platform payouts drain the balance needed for transfers. Hold a floor, or use linked transfers.
- Rounding a split across several sellers must return the exact total. Give the remainder to one named party.
- Refunding part of an order with several sellers needs allocation per line, shipping included.
- Instant payouts remove the time in which you could recover. Limit them to sellers with history.
- Changes of bank details after a login from a new device are the signature of a seller account takeover.

## Verify

- Walk through sale, partial refund, dispute lost, dispute won and returned payout in test mode; the ledger balances after each.
- Make a seller negative and confirm that payouts stop and future sales repay it.
- Daily: sum of ledger seller balances plus platform balance equals processor balances.
- Run the payout job twice for the same day; each seller is paid once.
- Check that crossing a reporting threshold raises a task before the deadline, not at year end.

## References

- [Stripe Connect separate charges and transfers](https://docs.stripe.com/connect/separate-charges-and-transfers)
- [Stripe disputes on Connect platforms](https://docs.stripe.com/connect/disputes)
- [15 U.S.C. 45f, INFORM Consumers Act](https://www.law.cornell.edu/uscode/text/15/45f)
- [IRS, understanding Form 1099-K](https://www.irs.gov/businesses/understanding-your-form-1099-k)
