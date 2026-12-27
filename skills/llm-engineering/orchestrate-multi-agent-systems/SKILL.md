---
name: orchestrate-multi-agent-systems
description: Split work between a coordinating agent and workers with explicit briefs, isolated state, bounded fan-out and a merge step. Use when one context cannot hold the material, when research or review parallelises cleanly, when sub-agents duplicate work or contradict each other, or when deciding whether several agents are justified at all.
license: MIT
metadata:
  subcategory: agents
  technologies: any
  stage: design
  level: senior
  environment: backend service
  tools: python
  outputs: agent topology, worker brief template, merge and failure policy
  related: design-agent-loops, manage-agent-context-windows, evaluate-agents-end-to-end, decide-between-workflow-and-agent, reduce-llm-inference-costs
  version: '1.0'
  provenance: original
---

# Orchestrate multi-agent systems

End state: each worker has a self-contained brief and its own state, the coordinator integrates evidence instead of summaries of summaries, and the design beats a single agent given the same token budget.

## Decisions

| Work | Structure |
|---|---|
| Reading many sources to answer one question | Fan out readers, one writer |
| Independent items (files, tickets, companies) | Map over items in code; a coordinator model is unnecessary |
| Tightly coupled edits to one design | A single agent. Implicit decisions conflict when split |
| Independent check of a result | Fresh-context reviewer given the artefact, not the author's reasoning |
| Specialists with different permissions | Separate agents, because isolation is the point |

The rule behind the table: parallelise reading, serialise deciding. Anthropic reported that agents use roughly 4 times the tokens of a chat and multi-agent systems roughly 15 times, so the task's value has to carry that.

## Workflow

1. **Beat this baseline first**: one agent, same total tokens, with compaction. Much of the reported gain from extra agents is simply extra tokens.
2. **Write the brief as a contract**: objective, why it matters, what is already known or ruled out, inputs by path, boundaries with siblings, return format, budget, and what to do when blocked. The worker sees nothing else.
3. **Settle shared decisions before fan-out.** Interfaces, names, file ownership and style go into every brief verbatim.
4. **Isolate writes.** One worktree, branch or sandbox per worker, and one owner per file. Merging is a named step with a named agent.
5. **Return artefacts plus a short report.** Workers write findings to files with source links and return paths. Passing prose up through layers loses qualifiers at each hop.
6. **Bound the tree**: maximum workers, depth of one unless proven otherwise, and a shared budget held in code. A worker that can spawn workers can exhaust an account.
7. **Plan for partial failure.** Decide the quorum up front. The final output states which workers did not finish.

## Pitfalls

- **Vague briefs.** "Research the market" sent to three workers returns the same five web pages three times. Give each an exclusive slice.
- **Errors laundered into facts.** A worker's guess arrives at the coordinator in confident prose. Require a source or "unverified" for each claim, and have the coordinator open the evidence for anything decisive.
- **Leading the reviewer.** Handing over your conclusion gets it confirmed. Supply the artefact and the criteria only.
- **Waiting on the slowest.** A synchronous join gives p100 latency. Set a deadline and proceed with the quorum.
- **Agents talking freely to each other.** Peer chat grows quadratically and drifts from the task. Route through shared files or the coordinator.
- **Injection crossing the boundary.** A worker that read hostile web content can pass instructions upward. Treat worker reports as data in the coordinator.

## Verify

- Compare with the single-agent baseline on success, total tokens and wall-clock, across at least 20 tasks.
- Kill one worker at random during a run. The result is still produced and names the gap.
- Measure overlap between workers' fetched sources; above about a quarter, the briefs are not separating the work.
- One trace id links the coordinator and every worker.

## References

- [Anthropic multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system)
- [Don't build multi-agents (Cognition)](https://cognition.ai/blog/dont-build-multi-agents)
