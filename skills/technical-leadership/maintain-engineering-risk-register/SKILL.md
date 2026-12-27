---
name: maintain-engineering-risk-register
description: Keep a short risk register with cause-event-impact statements, probabilities, triggers, paid-for mitigations and a schedule reserve you can defend. Use when a risk list is copied week to week unchanged, everything is rated medium, a known risk still caught the project out, or someone asks how much buffer to add. Not for security threat analysis; see threat-model-with-stride.
license: MIT
metadata:
  subcategory: planning
  technologies: any, python
  stage: operate
  level: senior
  environment: any
  tools: python3
  outputs: risk register, schedule reserve estimate
  related: threat-model-with-stride, estimate-work-with-ranges-and-risk, manage-cross-team-dependencies, plan-quarterly-engineering-roadmap
  version: '1.0'
  provenance: original
---

# Maintain an engineering risk register

End state: ten or fewer live risks, each with a trigger someone is watching, and a reserve in days derived from them instead of a round 20%.

## Discover

- Run a 30-minute premortem: "It is six months from now and this failed. Write down why." Collect answers silently before any discussion, or the first speaker's fear dominates.
- Mine the last three postmortems and late projects for causes. Recurrence is the best probability estimate you have.
- Separate types. An *issue* has already happened and needs an owner today. An *assumption* needs a check date. Only uncertain future events are risks.

## Workflow

1. **Write cause, event, impact.** "Because the vendor's bulk API is undocumented above 1,000 rows, the backfill may be throttled, adding 10-25 days." A bare "vendor risk" cannot be mitigated or closed.
2. **Estimate in probabilities and days or money,** not colours. Multiplying ordinal 1-5 scores gives arbitrary ranks: a 1x5 catastrophe ties with a 5x1 nuisance.

   ```text
   ID  Cause -> event -> impact | P | Days lo/likely/hi | Trigger (metric, date) | Response | Cost | Owner | Last change
   ```

3. **Choose a response whose cost is below the exposure it removes.** At 30% x 20 days, exposure is 6 days; an 8-day mitigation is a poor trade unless the tail is unacceptable.
4. **Give each a trigger that fires early:** "By 10 March the 5,000-row test has not passed." The date the damage arrives is not a trigger.
5. **Put mitigations in the plan as normal work items.** Mitigation that lives only in the register does not get done.
6. **Derive the reserve by simulation,** since summing expected values hides the bad cases:

   ```python
   import random
   risks = [(0.30, 10, 15, 25), (0.15, 20, 30, 60), (0.50, 3, 5, 8)]  # p, low, likely, high
   def one():
       return sum(random.triangular(lo, hi, mode) for p, lo, mode, hi in risks if random.random() < p)
   runs = sorted(one() for _ in range(20000))
   print("P50", round(runs[10000], 1), "P80", round(runs[16000], 1), "P95", round(runs[19000], 1))
   ```

7. **Review fortnightly by exception:** what fired, what changed, what expired. Close risks whose window has passed and return their reserve.

## Decisions

| Response | Choose when |
|---|---|
| Avoid | A design or scope change removes the cause cheaply |
| Reduce | A test or spike moves P substantially within days |
| Transfer | A contract genuinely pays for the loss; reputation stays with you |
| Accept | Exposure is small, or no action beats waiting; record who accepted it |

Low probability with ruinous impact (data loss, legal breach) does not belong in the average. Handle it with a tested control regardless of score.

## Pitfalls

- **Correlated risks treated as independent.** Three items that share one overloaded engineer fire together, so the simulation understates the tail. Merge them or model the common cause.
- **Unchanged scores for three reviews.** Either nobody is looking or it is a permanent condition; make it an assumption in the plan.
- **The register as cover.** Listing a risk nobody with budget has read is not disclosure. Send the top three to the sponsor with the decision you want.

## Verify

- Every live entry changed, was reaffirmed with evidence, or closed in the last 30 days.
- Each trigger has a date or alert that exists outside the register.
- At project end, compare predicted probabilities with outcomes: of those rated about 30%, close to a third should have occurred. Note items that hurt you and were never listed.
- Rerun the simulation after each closure; the reserve should shrink over time.

## References

- [NIST SP 800-30, conducting risk assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final)
- [Python random.triangular](https://docs.python.org/3/library/random.html#random.triangular)
