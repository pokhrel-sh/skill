---
name: evaluate-vendors-with-proof-of-concept
description: Run a time-boxed vendor proof of concept with pass thresholds fixed beforehand, your own worst-case data, and tests of export, support and limits. Use when choosing between two or three products, a polished demo is driving the choice, or a trial has drifted for months without a verdict. Not for deciding whether to buy at all; see analyze-build-versus-buy.
license: MIT
metadata:
  subcategory: decisions
  technologies: any
  stage: test
  level: senior
  environment: any
  tools: none
  outputs: poc charter, scored results, recommendation
  related: analyze-build-versus-buy, compare-technical-approaches-with-decision-matrix, run-time-boxed-technical-spikes, design-realistic-load-tests
  version: '1.0'
  provenance: original
---

# Evaluate vendors with a proof of concept

End state: a verdict on a fixed date, against thresholds nobody could adjust after seeing the results.

## Discover

- Cut to two finalists, three at most, using documents alone: data residency, required certifications, price at year-three volume, API coverage. A trial costs engineer-weeks per vendor.
- List the reasons this category has hurt you before. Each one becomes a test.
- Confirm the trial environment matches the plan you would buy. Trials may have higher limits, or shared capacity that is slower than production.

## Workflow

1. **Freeze a charter before any vendor contact in the trial:**

   ```text
   Question: can product X serve catalogue search for the EU store?
   Box: 3 weeks, 2 engineers. Verdict: 28 June, by NAME
   Must pass (any failure ends it):
     M1 p95 under 150 ms at 400 queries/s with our 12M documents
     M2 full reindex under 4 hours
     M3 complete export in a documented format, by us, without a ticket
   Scored, weights fixed today: relevance on 200 judged queries 40, operations 25,
     developer effort 20, cost 15
   Baseline: current system measured on the same tests
   ```

2. **Test the likeliest dealbreaker first.** If M1 fails on day two, you get back two weeks.
3. **Use representative data, including the ugly part:** largest tenant, longest document, wrong encodings, duplicate IDs. Mask personal data, and sign a data processing agreement before any real records leave.
4. **Have your engineers do the integration.** Vendor engineers may answer questions; log every question and hours to reply. If they write the configuration, you have tested their staff.
5. **Break it on purpose:** revoke a key, exceed the rate limit, send a malformed batch, cut the network mid-import. Record the error text and whether recovery needed a person.
6. **Test the relationship.** Submit a real technical ticket through the normal channel, not the account executive. Read twelve months of their status page and compare with an incident a reference customer remembers.
7. **Rehearse leaving:** export, count records, compare checksums or field samples, delete the account's data and ask for confirmation.
8. **Score independently,** then compare notes. Discuss only criteria where scorers differ by two or more points.

## Decisions

- Both pass every must: choose on operations and exit rather than small feature gaps.
- Neither passes: report that. Do not lower a threshold in the same meeting; reopen requirements separately.
- One fails narrowly with a promised fix: accept only if the fix is a contract term with a termination right.
- Incumbent scores within about 10% of the winner: switching costs normally outweigh the gain.

## Pitfalls

- **Trial code becoming production.** Keep it in a throwaway repository with credentials that expire on verdict day.
- **Reference calls arranged by the vendor.** Ask for a customer who left, or find one yourself. Ask, "What do you work around every week?"
- **Synthetic load with one repeated query.** It measures their cache. Replay a sampled log with its natural distribution.
- **Extension by momentum.** A third extra week usually means that the question was vague, not that the evidence is close.

## Verify

- The charter's timestamp precedes the first result, and weights are unchanged.
- A colleague can rerun the load and export tests from the repository.
- Every must-pass line has a number and a link to raw output.
- Contract terms cover the behaviour you observed: limits, uptime credits, export, price at volume.

## References

- [UK Service Manual: choosing technology](https://www.gov.uk/service-manual/technology/choosing-technology-an-introduction)
- [NIST SP 800-161 supply chain risk management](https://csrc.nist.gov/pubs/sp/800/161/r1/upd1/final)
