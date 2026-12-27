---
name: write-engineering-strategy
description: Write an engineering strategy as diagnosis, guiding policies and funded actions, then test it against real recent decisions. Use when teams keep relitigating the same choices, the current strategy is a list of goals or values, every team picks its own stack, or a new leader is asked for a technical direction. Not for scheduling work; see plan-quarterly-engineering-roadmap.
license: MIT
metadata:
  subcategory: writing
  technologies: any
  stage: design
  level: staff
  environment: any
  tools: none
  outputs: engineering strategy document, policy test log
  related: write-technical-design-docs, plan-quarterly-engineering-roadmap, run-rfc-process, analyze-build-versus-buy
  version: '1.0'
  provenance: original
---

# Write an engineering strategy

End state: two engineers who have never spoken apply the document to the same dilemma and reach the same answer, and at least one wanted project is stopped because of it.

## Discover

- Gather five or more recent design docs, plus the disputes behind them. Strategy is extracted from repeated decisions far more reliably than invented. With fewer than that, write design docs first.
- List the last ten contested technical choices: options, winner, who decided, weeks spent. Recurring arguments mark where policy is missing.
- Get constraints in figures: headcount plan, infrastructure spend and growth, incident hours, regulatory dates, runway or budget cycle.

## Workflow

1. **Write the diagnosis so an opponent agrees with it.** Facts and the crux only, no remedy. "Four of nine teams run their own Kafka; 60% of last year's Sev1 hours came from those clusters; no hiring until Q3."
2. **Choose at most five guiding policies.** Each states what you do, what you give up, and who may grant an exception.

   ```text
   Policy: New services use the shared Postgres platform.
   Because: diagnosis items 2 and 4
   We give up: per-team choice of datastore; some workloads will run slower
   Exception: storage lead, in writing, with an owner for on-call, expires in 12 months
   Review: when platform p99 write latency exceeds 50 ms for a month
   ```

3. **Apply the inversion test.** Negate each policy. If the negation is absurd ("we will not value reliability"), it is a slogan, so delete it. A sensible company could follow the opposite of a real policy.
4. **Attach actions with people and dates.** A policy without a funded first step within a quarter is a wish.
5. **Replay history.** Run the ten contested choices through the draft. Log what it would have decided. Where it says nothing, or gives a result you would refuse, repair the policy.
6. **Preview individually** with those who lose something, before any group review. Ask, "Which project of yours would this stop?"
7. **Publish short:** one to three pages, with evidence in an appendix.

## Decisions

- Diagnosis disputed: stop and settle the facts. Debating policies over a contested diagnosis goes nowhere.
- Company direction unclear: write down your assumption about it and have the executive confirm that sentence. Waiting for a perfect business strategy is a common reason none is written.
- Several strategies pulling apart: a two-to-three-year vision may be needed, but only once those strategies exist.

## Pitfalls

- **Goals dressed as strategy.** "Reach 99.99%" names a target and no approach.
- **Policy with a silent grandfather clause.** Existing violations go unmentioned, so everyone cites them as precedent. List them, with migrate, tolerate or retire beside each.
- **Exceptions given in chat.** They become the real policy. Keep a public list; more than about one exception per five applications means the rule is wrong.
- **Technology names in the diagnosis.** "We lack Kubernetes" smuggles in the answer.

## Verify

- Hand the text and two fresh dilemmas to three engineers separately. Differing answers identify the ambiguous sentence.
- Name the work that ended or was declined as a result. None after a quarter means the document is decorative.
- Search subsequent design docs for citations of it.
- Every diagnosis figure links to its source query or report.

## References

- [Good engineering strategy is boring](https://lethain.com/good-engineering-strategy-is-boring/)
- [Writing engineering strategy, StaffEng](https://staffeng.com/guides/engineering-strategy/)
