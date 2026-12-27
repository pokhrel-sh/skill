---
name: evaluate-agents-end-to-end
description: Evaluate multi-step agents by final environment state, with resettable sandboxes, repeated trials, trajectory diagnostics and cost. Use when an agent's transcript looks fine but the task was not done, when comparing agent harnesses or models, when results change every run, or when a benchmark score seems too good. Not for single-response features; see build-llm-evaluation-suites.
license: MIT
metadata:
  subcategory: evaluation
  technologies: any
  stage: test
  level: senior
  environment: linux
  tools: docker, python
  outputs: task set with state checks, trial runner, pass^k and cost report
  related: build-llm-evaluation-suites, build-llm-judges, make-autonomous-agents-reliable, design-agent-loops, evaluate-agent-skills
  version: '1.0'
  provenance: original
---

# Evaluate agents end to end

End state: each task starts from an identical environment, is graded on what changed in the world, and is reported as a distribution over trials.

## Workflow

1. **Write a task as four parts**: initial state (image, fixtures, accounts), instruction, a checker that inspects the end state, and a reference solution proving that it is solvable.
2. **Grade outcomes, not routes.** Query the database, run hidden tests, diff the files. Agents find valid paths you did not foresee, and "must call search first" fails them wrongly.
3. **Check for damage too.** Assert that unrelated rows, files and messages are unchanged. An agent that fixes the bug and deletes a config passes a naive test.
4. **Isolate each trial.** New container, no shared disk, cache or git history, and a network policy. Leftover files from trial 1 become hints in trial 2.
5. **Simulate counterparts.** Fake external APIs with state and with failure modes. For conversational agents use a scripted or model-driven user holding a hidden goal, and check that the simulator itself behaves.
6. **Run 3-8 trials per task.** Report pass rate, `pass@k` (at least one success) and `pass^k` (all succeed). The first suits work where a person picks the best result; the second suits unattended use.
7. **Attach diagnostics**: turns, tokens, cost, wall-clock, tool-error rate, exit reason. They explain a score and do not replace it.
8. **Read transcripts of every failure and a sample of passes.**

## Decisions

| Symptom in the results | Look at |
|---|---|
| 0% across all trials | Broken task, missing permission or ambiguous instruction, before capability |
| 100% on a hard task | Leaked answer, weak checker, or edited tests |
| High pass@k, low pass^k | Variance: add verification or clearer tools |
| Fails by budget | Raise the budget once to see whether capability or efficiency is the limit |

When comparing harnesses, hold the model constant; when comparing models, hold the harness constant but permit each its documented settings. Report both sides' budgets.

## Pitfalls

- **Answers available in the environment.** The fix sits in future git commits, a pip cache or on the web. Strip history and block egress, then search the transcripts for the reference text.
- **Checkers reachable by the agent.** Copy tests in only after it finishes, and restore any that existed before.
- **Under-specified tasks.** If the hidden test requires a function name the instruction never mentions, you are measuring luck. Two people should solve it from the text alone.
- **Resource noise.** Overloaded hosts cause timeouts that look like model failure. Record CPU throttling and out-of-memory kills per trial.
- **Clock and seed.** Freeze dates in fixtures, or a task about "last month" expires.

## Verify

- The reference solution passes and a no-op agent fails on every task. Run both in CI whenever tasks change.
- Two consecutive runs of the same agent give overlapping intervals, resampling by task.
- A deliberately destructive agent, one that solves the task and wipes a directory, is marked as failing.

## References

- [tau-bench](https://arxiv.org/abs/2406.12045)
- [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- [SWE-bench Verified, on task quality](https://openai.com/index/introducing-swe-bench-verified/)
- [Inspect evaluation framework](https://inspect.aisi.org.uk/)
