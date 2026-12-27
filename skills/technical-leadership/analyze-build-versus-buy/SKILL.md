---
name: analyze-build-versus-buy
description: Decide between building, buying or adopting open source with a three-year cost model, exit cost and the point where the answer flips. Use when someone says "we could build that in a week", a renewal quote jumps, or a team wants to replace a SaaS tool. Not for testing shortlisted products hands-on; see evaluate-vendors-with-proof-of-concept.
license: MIT
metadata:
  subcategory: decisions
  technologies: any
  stage: discover
  level: senior
  environment: any
  tools: spreadsheet
  outputs: cost model, build or buy decision memo
  related: evaluate-vendors-with-proof-of-concept, compare-technical-approaches-with-decision-matrix, vendor-or-fork-dependencies-responsibly, model-infrastructure-unit-economics, write-architecture-decision-records
  version: '1.0'
  provenance: original
---

# Analyse build versus buy

End state: a memo in which the figures, the assumption that would flip the decision, and the roadmap item sacrificed are all visible to whoever signs.

## Discover

- List what is used today, not the vendor's feature list. Teams often need a fifth of the product; the build estimate should cover that fifth plus what audit and support demand.
- Pull real volumes and growth. Find the pricing unit (seat, event, host, monthly active user) and which of your numbers drives it.
- Read the contract for auto-renewal and its notice window, annual uplift cap, overage rate and data-return terms. Missing the notice date can decide this for you.
- Ask, "Would a customer choose us because of this?" If not, building needs a strong cost or constraint argument.

## Workflow

1. **Always compare at least four options:** buy, self-host open source, build, and do nothing for a year.
2. **Fill the same rows for each, over three years:**

   ```text
   Row                                 Buy        Self-host     Build
   Licence at volumes Y1/Y2/Y3
   Integration, migration (eng-weeks)
   Ongoing ownership (eng-weeks/year)
   Infrastructure, storage, egress
   Security review, compliance evidence
   Exit: export, rewrite, overlap
   Roadmap item displaced (name it)
   ```

3. **Convert engineer-weeks at a loaded rate from finance.** Salary alone understates it.
4. **Charge maintenance to the build.** Start at 20% of the initial effort per year, then replace that with your history from a comparable internal tool: commits, tickets and pages over twelve months.
5. **Charge ownership to the purchase as well.** Someone handles upgrades, access reviews, invoices, incidents and support tickets.
6. **Reprice at 3x volume and at the plan tier you will need.** SSO, audit logs, data residency and higher API limits commonly sit in the top tier.
7. **Compute the flip point.** Example: buying costs 90k/year. Building costs 24 weeks at 4k = 96k, then 5 weeks/year = 20k. Over three years that is 270k against 156k, so building looks better by 114k. If the build takes 42 weeks, and maintenance grows in proportion, the advantage has disappeared. Is an overrun of about 1.8x plausible here?
8. **Write the memo:** choice, flip condition, exit plan, named owner, and the date to revisit it (before the notice window).

## Decisions

| Evidence | Leans |
|---|---|
| Differentiates the product, requirements change monthly | Build |
| Commodity with regulatory burden (payments, tax, identity) | Buy |
| Mature open source and a team that already operates its datastore | Self-host |
| Need is uncertain | Rent monthly, avoid multi-year terms |
| Vendor outage stops your revenue and there is no fallback | Build, or buy with a degraded mode |

## Pitfalls

- **Comparing a finished product with a prototype.** The week-long version lacks permissions, audit history, UI, backfills and documentation.
- **Free licence read as free.** Self-hosting trades invoices for on-call.
- **Heavy customisation of a bought product.** You carry build costs and upgrade pain together. If more than a few integration points need custom code, treat it as a build.
- **Wrapping everything in an abstraction "to switch later".** It reduces code change, not data migration, which is usually the larger exit cost.
- **Sunk discount.** Multi-year savings only count if you are likely to stay at that volume.

## Verify

- Change each of the three largest assumptions by 50% either way. State which one reverses the choice.
- Obtain the vendor price in writing at the volume modelled for year three.
- Have someone who favours the losing option confirm its column is fair.
- At twelve months, compare actual ownership weeks and spend with the memo.

## References

- [UK Service Manual: choosing technology](https://www.gov.uk/service-manual/technology/choosing-technology-an-introduction)
- [Utility versus strategic dichotomy](https://martinfowler.com/bliki/UtilityVsStrategicDichotomy.html)
