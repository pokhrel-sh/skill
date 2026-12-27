---
name: build-rules-engines
description: Decide whether to externalise business rules, then implement decision tables, expressions or forward chaining with conflict handling, versioning and explanations. Use when eligibility or approval logic is scattered in if statements, business staff need to change rules without a release, two rules contradict, or nobody can explain an old decision. Not for insurance premium calculation; see build-insurance-rating-engines.
license: MIT
metadata:
  subcategory: engines-and-science
  technologies: dmn, cel, drools, java
  stage: design
  level: senior
  environment: backend service
  tools: decision table validator
  outputs: rule model, evaluator, versioned rule sets, decision log, regression suite
  related: build-insurance-rating-engines, build-pricing-and-promotion-engine, model-state-machines-explicitly, design-external-domain-specific-languages, build-spreadsheet-calculation-engine
  version: '1.0'
  provenance: original
---

# Build rules engines

End state: a named, versioned rule set turns an input document into a decision and a list of the rules that caused it, and any past decision can be reproduced.

## Decide whether to build one

Externalise rules only if at least two of these hold: they change more often than you release, someone outside engineering owns them, they vary by customer or jurisdiction, or decisions must be explained to a regulator. Otherwise a pure function with table-driven tests is better, since code already has review, types and a debugger.

| Shape of the logic | Use |
|---|---|
| Combination of inputs gives an output | Decision tables, following DMN |
| User-written condition on one record | An expression language that always terminates, such as CEL |
| Facts imply further facts, over many objects | Forward chaining with a Rete-type engine such as Drools |
| Steps over time, waiting, approvals | A workflow engine, not rules |

Most "rules engine" requests need the first row only.

## Workflow

1. **Collect 50 to 100 real past decisions**, including disputed ones, before modelling. They become the regression suite and reveal unwritten rules.
2. **Define the input schema** with types, units and what "missing" means. Three-valued logic must be explicit: unknown income is not zero income.
3. **Keep evaluation pure.** Fetch data beforehand, pass the evaluation date in, and let the caller perform effects. A rule that reads the clock or a database cannot be replayed.
4. **Give each table a hit policy.** *Unique* makes overlap an error and suits most eligibility tables. *First* depends on row order and hides contradictions. *Collect* gathers all reasons, which suits declines.
5. **Validate on save**: overlapping rows, gaps in ranges, unreachable rows, unknown fields, type errors. For numeric and enumerated columns this can be checked completely with interval partitioning.
6. **Version immutably with effective dates.** Publish creates a new version; the decision stores the version ID. Separate the date a rule takes legal effect from the date it was entered.
7. **Return an explanation**: matched rule IDs, input values used, version. Do not reconstruct it later from logs.
8. **Release rules like code**: draft, review by a second person, shadow run on recent traffic with a diff of changed outcomes, publish, roll back.

## Pitfalls

- **Salience numbers are a warning sign.** Once priorities appear, rule order has become a hidden program. Split the rules into stages with named intermediate results.
- Forward chaining can loop when a rule modifies a fact it matches. Use guards such as `no-loop` sparingly, and prefer deriving new facts to changing old ones.
- Boundaries: "over 65" and "65 or over" in adjacent rows. Test every threshold at, just below and just above.
- Free-form scripting in rules (JavaScript, Groovy) gives business users a production shell. Limit cost and capability.
- A rule editor without test cases next to it moves outages from engineers to analysts.
- Currency and percentages in binary floating point flip decisions precisely at thresholds.

## Verify

- Replay last quarter's inputs against the stored versions; every outcome matches the recorded one.
- The validator rejects a table with an intentional overlap and another with a gap.
- A person from the business changes a threshold in staging, sees which past cases would change, and reverts, without help.
- Measure evaluation time at the largest rule set and confirm it is bounded for hostile expressions.

## References

- [CEL specification](https://github.com/cel-expr/cel-spec)
- [Drools rule language reference](https://docs.drools.org/latest/drools-docs/drools/language-reference/index.html)
- [OMG Decision Model and Notation](https://www.omg.org/spec/DMN)
