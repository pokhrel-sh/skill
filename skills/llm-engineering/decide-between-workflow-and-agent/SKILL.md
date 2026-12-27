---
name: decide-between-workflow-and-agent
description: Decide whether a task needs one model call, a fixed multi-step pipeline, or a model-directed agent, using path predictability, error cost and compounding reliability. Use when a team says "let's build an agent", when an agent is slow and erratic at a routine process, or when a rigid pipeline keeps meeting cases it cannot express.
license: MIT
metadata:
  subcategory: agents
  technologies: any
  stage: design
  level: senior
  environment: any
  tools: none
  outputs: architecture decision record, reliability estimate, step map
  related: design-agent-loops, orchestrate-multi-agent-systems, compare-technical-approaches-with-decision-matrix, build-llm-evaluation-suites
  version: '1.0'
  provenance: original
---

# Decide between a workflow and an agent

End state: a recorded choice of the simplest control structure that meets the success rate, with the evidence that would justify moving up or down.

## Workflow

1. **Collect 20 real cases and write the steps an expert takes for each.** This is the whole decision. If the sequences are identical, you have a pipeline; if they branch in a few known ways, a router; if step three depends on what step two revealed, a loop.
2. **Prototype the single call.** Give a strong model the full context and ask for the result directly. Many "agents" are one call with good retrieval.
3. **Do the reliability arithmetic.** Independent steps multiply: ten steps at 95% succeed together about 60% of the time, and at 99% about 90%. Either shorten the chain or add checks that detect and repair.
4. **List actions with irreversible effects.** Each needs a deterministic gate whichever structure you choose.
5. **Estimate cost at volume**: turns times average context, since an agent resends its history on every turn.
6. **Write the decision with an exit condition**, for example "move the exceptions branch to an agent if more than 10% of invoices fall outside the four known layouts".

## Decisions

| Signal | One call | Workflow | Agent |
|---|---|---|---|
| Number of steps | One | Known | Unknown until under way |
| Path | None | Enumerable branches | Depends on findings |
| Checking the result | Schema or judge | A gate after each step | An objective test at the end |
| Latency target | Seconds | Seconds to a minute | Minutes are acceptable |
| Failure cost | Any, with review | High is acceptable, given gates | Must be reversible or sandboxed |
| Example | Classify a ticket | Extract, validate, post an invoice | Find why a build broke |

Mixed shapes are the usual answer: a workflow handles the known 85% and passes the remainder to a bounded agent whose output re-enters the same validation step. The reverse also works, with an agent choosing among tools that are themselves deterministic workflows.

## Pitfalls

- **Choosing an agent because the process is undocumented.** The ambiguity remains; now it is resolved differently on every run. Interview the people who do the work.
- **Prompting an agent to follow twelve fixed steps in order.** Code does that perfectly and at no cost. If the prompt reads like a flowchart, build the flowchart.
- **Judging from a demo.** One good run says little about a structure with variance. Run each candidate on the 20 cases, three times.
- **Workflow frozen around an old model's limits.** Decompositions built to help a weaker model can hold back a stronger one. Re-test the single call at each model upgrade.
- **Counting only tokens.** Agents also cost sandboxing, tracing, evaluation and on-call time.

## Verify

- The record contains measured success, p95 latency and cost per completed task for at least two structures on the same cases.
- Someone outside the team can say which step failed for any bad output in under five minutes. If the agent's trace does not permit that, the structure is not ready.
- The exit condition has an owner and a dashboard.

## References

- [Building effective agents](https://www.anthropic.com/research/building-effective-agents)
- [tau-bench, repeated-trial reliability](https://arxiv.org/abs/2406.12045)
