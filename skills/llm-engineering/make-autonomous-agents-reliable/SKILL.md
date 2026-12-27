---
name: make-autonomous-agents-reliable
description: Raise the repeat success rate of agents running unattended with environment checks, objective verification, small commits, recovery rules and production monitoring. Use when an agent succeeds in demos but fails one run in four, when overnight runs end in a broken state, or when moving from supervised to scheduled operation. Not for the loop mechanics; see design-agent-loops.
license: MIT
metadata:
  subcategory: agents
  technologies: any
  stage: operate
  level: staff
  environment: linux
  tools: git, sandbox
  outputs: reliability target, failure taxonomy, run harness, on-call runbook
  related: design-agent-loops, evaluate-agents-end-to-end, checkpoint-long-running-agents, add-human-approval-gates, design-security-boundaries-and-sandboxing
  version: '1.0'
  provenance: original
---

# Make autonomous agents reliable

End state: a stated success target measured over repeated runs, failures that leave the environment clean, and an alert when quality drifts.

## Workflow

1. **Measure repeatability, not best case.** Run each task k times and report the chance that *all* k succeed. An agent at 90% per run gets eight in a row right only 43% of the time.
2. **Classify 50 failed traces** by first cause: environment, tool error, missing context, wrong plan, false completion, budget, model capability. Environment and tool faults commonly lead, and no prompt fixes them.
3. **Prepare the environment deterministically.** Fresh sandbox, pinned dependencies, seeded data. Then run a preflight that proves the baseline: build passes, credentials work, disk is free. Abort before spending tokens if it fails.
4. **Give it an oracle.** Tests, type checks, a schema, a reconciliation total. Protect the oracle: mount tests read-only or diff them, since agents under pressure edit the check instead of the code.
5. **Work in small verified increments.** One item, verify, commit, update a progress file, next. A crash then costs one item, and a bad step reverts with one command.
6. **Write state for a successor with no memory.** A feature list with pass or fail status in JSON resists casual rewriting better than prose does.
7. **Define what to do when stuck.** After two failed approaches, restore the last good commit, record the attempt, skip the item. Never "try something else" without a limit.
8. **Finish with a contract check by separate code**: tree clean, no stray processes, artefacts exist, summary matches the diff.

## Decisions

| Autonomy level | Entry condition |
|---|---|
| Suggests, a person applies | Default for a new task type |
| Acts, a person merges | Target met on the evaluation set, rollback rehearsed |
| Acts and merges low-risk changes | Weeks of reviewed runs with no serious escape, and a kill switch that has been used in a drill |

Cap blast radius independently of trust: a dedicated identity, minimal scopes, egress allow-list, spending limit.

## Pitfalls

- **Retrying the entire run until it passes.** That hides a 60% agent and multiplies side effects. Count first-attempt success separately.
- **Success reported by the agent itself.** Compute it from the oracle, then track how often the self-report disagrees.
- **Silent degradation.** A model alias update, a changed website or an expired token shifts results without errors. Schedule a canary task with a known answer.
- **Alerting on exceptions only.** Unattended agents fail politely, with a well-written report of work not done. Alert on outcome rate, cost per success and duration outliers.
- **Overlapping schedules.** Yesterday's slow run still holds the branch when today's begins. Use a lock with expiry.

## Verify

- The dashboard shows first-attempt success, all-k success, cost per completed task and human-correction rate per task type.
- Chaos drill: revoke a credential, fill the disk and return 500s from a dependency. Each ends in a clean tree and an actionable message.
- The kill switch stops every active run within the promised time.

## References

- [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
- [tau-bench, the pass^k metric](https://arxiv.org/abs/2406.12045)
