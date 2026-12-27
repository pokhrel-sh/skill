---
name: build-llm-evaluation-suites
description: Build an automated evaluation suite for an LLM feature with representative cases, layered graders, repeat runs, statistics and a CI gate. Use when quality is judged by vibes, when a model upgrade needs a go or no-go answer, when scores swing between identical runs, or when the suite is green yet users complain. Not for tuning one prompt; see engineer-prompts-against-test-cases.
license: MIT
metadata:
  subcategory: evaluation
  technologies: any
  stage: test
  level: senior
  environment: ci
  tools: python
  outputs: case dataset, graders, runner, CI gate, baseline report
  related: build-llm-judges, evaluate-agents-end-to-end, engineer-prompts-against-test-cases, compare-models-statistically, evaluate-retrieval-quality
  version: '1.0'
  provenance: original
---

# Build LLM evaluation suites

End state: one command compares two configurations on the same cases, reports a difference with uncertainty and cost, and fails the build on a real regression.

## Workflow

1. **Name the decision the suite serves**: "may we ship this change?" That fixes the acceptable regression, and from it the sample size.
2. **Gather cases from failures and traffic.** Start with 20-50 drawn from real incidents and logs. Every production complaint becomes a case before it is fixed.
3. **Keep two sets.** *Regression* cases should pass nearly always and gate merges. *Capability* cases are hard, pass perhaps half the time, and show progress. Mixed into one average, each hides the other.
4. **Grade with the cheapest valid method, in layers**: exact or schema checks, then programmatic checks (it compiles, numbers reconcile, the citation exists), then a calibrated model judge, then people on a sample.
5. **Capture everything per run**: inputs, rendered request, output, model string returned, tokens, latency, grader version and grader reasoning.
6. **Repeat and pair.** Run each case several times, average within the case, then compare configurations case by case. Resample *cases* for the interval, not individual runs, because runs of one case are correlated.
7. **Gate on the lower bound** of the paired difference against your tolerance, plus zero failures on a short list of must-pass cases.

## Decisions

| To detect, at an 80% baseline | Independent cases needed per arm, roughly |
|---|---|
| 10-point change | 200-300 |
| 5-point change | 1,000 |
| 2-point change | 6,000 |

Those are unpaired figures at 80% power. Pairing cuts them sharply when both versions agree on most cases, which is the reason to reuse the same inputs. If you still cannot afford the number, gate only on must-pass cases and treat the average as advisory.

## Pitfalls

- **Infrastructure errors scored as failures.** Rate limits and timeouts make the new model look bad. Report them separately and rerun.
- **Grader version changed along with the model.** Re-grade the stored baseline outputs with the new grader before comparing.
- **Leakage.** Few-shot examples, fine-tuning data or retrieval indexes that contain evaluation cases. Check by hash and by near-duplicate search.
- **A saturated suite.** At 99% it can only detect disasters. Retire easy cases to a nightly run and add harder ones.
- **A case no one can pass.** When every configuration fails, read the case; wrong references are common. Have a person solve a sample.
- **Response caching left on in the runner.** Repeats return the same text and variance looks like zero.

## Verify

- Run the same configuration against itself. The reported difference should straddle zero, and the gate should pass in nearly every one of 20 attempts.
- Sabotage the prompt by deleting a key instruction. The gate must fail.
- Someone reads 20 random transcripts per release and records disagreements with the graders.
- The run's cost and duration are printed, and the merge-gating subset finishes within the CI time budget.

## References

- [A statistical approach to language model evaluations](https://arxiv.org/abs/2411.00640)
- [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- [OpenAI evaluation guide](https://developers.openai.com/api/docs/guides/evals)
- [Inspect evaluation framework](https://inspect.aisi.org.uk/)
