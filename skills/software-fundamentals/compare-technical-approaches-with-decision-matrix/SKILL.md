---
name: compare-technical-approaches-with-decision-matrix
description: Compare two to five technical options using gates, weighted criteria backed by evidence, and a sensitivity check, ending in a recorded decision. Use when a design debate keeps looping, someone asks "should we use X or Y", or a scoring spreadsheet is being used to justify a favourite. Not for vendor procurement trials or make-or-buy economics; see evaluate-vendors-with-proof-of-concept and analyze-build-versus-buy.
license: MIT
metadata:
  subcategory: discovery
  technologies: any
  stage: design
  level: senior
  environment: any
  tools: none
  outputs: decision matrix with evidence links, sensitivity result, decision record
  related: run-time-boxed-technical-spikes, write-architecture-decision-records, analyze-build-versus-buy, evaluate-vendors-with-proof-of-concept, run-rfc-process
  version: '1.0'
  provenance: original
---

# Compare technical approaches with a decision matrix

End state: a choice that survives a change in weights, with the one fact that would reverse it written beside it.

## Workflow

1. **Name the decision's reversibility and deadline.** If switching later costs under about a week, pick the option the team knows and stop here. A matrix is overhead for reversible choices.
2. **Always include "do nothing" and "the boring one we already run".** They set the baseline that others must beat, including the cost of learning and on-call.
3. **Turn hard constraints into gates, not scores.** Licence, data residency, required platform and supported language version are pass or fail. An option that fails a gate is out, however well it scores elsewhere.
4. **Choose four to seven criteria that differ between the options.** If every option scores the same on "community", remove the row; it only dilutes the ones that matter.
5. **Fix weights before scoring**, ideally by having each stakeholder split 100 points separately. Large disagreement there is the actual argument; settle it first.
6. **Anchor each scale with observable levels.** "5 = p99 under 20 ms in our spike, 3 = under 100 ms, 1 = over 100 ms or untested".
7. **Attach evidence to every cell**: a measurement, a documentation link, or the word "guess". Spend remaining time only on guesses in heavy rows.
8. **Run the sensitivity check**, then write the decision record.

## Sensitivity check

```python
weights = {"ops_cost": 35, "fit": 30, "latency": 20, "migration": 15}
scores = {
    "postgres": {"ops_cost": 5, "fit": 3, "latency": 3, "migration": 5},
    "kafka":    {"ops_cost": 2, "fit": 5, "latency": 4, "migration": 2},
}
def winner(w):
    return max(scores, key=lambda o: sum(w[c] * scores[o][c] for c in w))
print("base:", winner(weights))
for c in weights:
    for factor in (0.5, 1.5):
        if winner({**weights, c: weights[c] * factor}) != winner(weights):
            print("flips when", c, "x", factor)
```

Also move every "guess" one point against the leader. If the winner changes in either test, the matrix has not decided anything; get evidence for that cell or let the decision owner choose openly.

## Decisions

- Scores within about 10% of each other: treat as a tie and break it on reversibility, then team familiarity.
- One option wins on capability and loses on operations: ask who will be paged. Without a named owner it loses.
- A new option appears late: run it through the gates only. Reopen the scoring if it passes all of them and beats the leader on the heaviest criterion.

## Pitfalls

- **Double counting.** "Performance", "scalability" and "throughput" as three rows triples one opinion.
- **Feature checklists.** "Supports X" from a marketing page says nothing about limits; look for the quota page and open issues.
- **Comparing a tuned incumbent with a default newcomer**, or the reverse. Give each the same tuning effort and state it.
- **Ignoring exit cost.** Record how data leaves each option; this is the criterion most often absent and most regretted.
- **Precision theatre.** Totals such as 3.87 versus 3.79 are noise from a five-point scale.

## Verify

- A sceptic of the winner agrees that their option was described fairly and that the weights predate the scores.
- The record names the reversal condition, for example "revisit above 20,000 msg/s", and somewhere that number is monitored.
- No heavy-weight cell still says "guess".

## References

- [ADR templates, including MADR's considered options](https://adr.github.io/madr/)
- [ThoughtWorks: lightweight decision records](https://www.thoughtworks.com/radar/techniques/lightweight-architecture-decision-records)
