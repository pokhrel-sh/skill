---
name: run-time-boxed-technical-spikes
description: Plan and run a short throwaway experiment that answers one technical question with evidence and a recorded decision. Use when a team is debating whether a library, protocol or approach will work, an estimate is blocked by an unknown, or a proof of concept has quietly become the product. Not for scoring several known options; see compare-technical-approaches-with-decision-matrix.
license: MIT
metadata:
  subcategory: discovery
  technologies: any
  stage: discover
  level: mid
  environment: any
  tools: git
  outputs: spike question with kill criteria, evidence log, decision note
  related: estimate-work-with-ranges-and-risk, compare-technical-approaches-with-decision-matrix, write-architecture-decision-records, evaluate-vendors-with-proof-of-concept
  version: '1.0'
  provenance: original
---

# Run time-boxed technical spikes

End state: one question answered yes, no or "not within the box", with reproducible evidence, and the experimental code out of the main line.

## Workflow

1. **Phrase the question so that it can fail.** "Look into Kafka" cannot. "Can one consumer sustain 5,000 msg/s of our 4 KB payload with p99 under 200 ms on a 2-vCPU container?" can.
2. **Write the consequences first**: "If yes we do A; if no we do B." If both answers lead to the same plan, cancel the spike.
3. **Set the box and a midpoint check.** Start at one to three days for one person. At the halfway mark, if you are still fighting setup, record that: integration cost is itself a finding.
4. **Attack the riskiest assumption with production-shaped input.** Use a sanitised copy of the ugliest real data, the real network path and the real auth method. Tutorials exercise none of these.
5. **Skip everything the question does not need**: tests, config, styling, error handling. Note each skipped item, because that list becomes the estimate for the real build.
6. **Log as you go** in a scratch file: command, version, result. Pin versions, since "it worked" is meaningless without them.
7. **Close it.** Write the decision note, tag the code and remove the branch:

   ```bash
   git tag -a spike/kafka-throughput -m "Answer: yes at 1 partition, no at 200-byte batches"
   git push origin spike/kafka-throughput
   git branch -D spike-kafka
   ```

   A tag keeps the evidence reachable without a branch that looks mergeable.

## Decision note

```text
Question / Answer / Confidence and what would change it
Setup: versions, hardware, data shape, commands to rerun
Observed: numbers, including runs that contradicted the answer
Not tested: failure modes, upgrades, security review, cost at scale
Next: chosen path and revised estimate range
```

## Decisions

| At the end of the box | Do |
|---|---|
| Clear answer | Decide the same day; evidence goes stale as versions move |
| Partial, and one specific experiment remains | Extend once, by at most half the original box, with that experiment named |
| Still unclear with no obvious next experiment | Treat it as "no" for planning and pick the known option |
| Works, but only after undocumented workarounds | Count it as a "no" unless someone will own those workarounds |

## Pitfalls

- **Promotion by exhaustion.** The demo impresses someone and ships. Use a language, repository or directory that production deploys cannot pick up, or say on screen that data is discarded.
- **Local-loopback benchmarks.** No latency, no TLS and a warm cache; results are usually optimistic by more than the difference you are trying to measure.
- **Confirming the favourite.** Have the author state beforehand which observation would change their mind.
- **Testing the feature, not the failure.** For infrastructure, spend a third of the box killing nodes, filling disks and expiring credentials. Happy paths rarely distinguish candidates.
- **Spikes as hidden work.** Untracked ones make velocity unexplainable; give each a ticket with its question as the title.

## Verify

- Somebody else reruns the logged commands and lands on the same conclusion.
- The estimate or design that was blocked has been updated and cites the note.
- `git branch -r --list '*spike*'` returns nothing older than the box.

## References

- [The Art of Agile Development: spike solutions](https://www.jamesshore.com/v2/books/aoad2/spike_solutions)
- [Architectural decision records](https://adr.github.io/)
