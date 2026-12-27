---
name: engineer-prompts-against-test-cases
description: Improve a prompt by running every revision against a fixed set of real inputs with paired comparison and a held-out split. Use when a prompt was tuned by eyeballing a playground, when fixing one input breaks another, when two wordings score within a few points of each other, or before shipping a prompt edit. Not for building the grader harness itself; see build-llm-evaluation-suites.
license: MIT
metadata:
  subcategory: prompting
  technologies: any
  stage: implement
  level: mid
  environment: any
  tools: python
  outputs: revised prompt, case file, per-case comparison
  related: build-llm-evaluation-suites, manage-prompt-versions, design-few-shot-examples, produce-reliable-structured-outputs, compare-models-statistically
  version: '1.0'
  provenance: original
---

# Engineer prompts against test cases

End state: a prompt whose advantage over the previous one is visible case by case on inputs you did not tune on, with the reason for each instruction recorded.

## Workflow

1. **Collect 30-50 real inputs before editing anything.** Pull them from production logs or support tickets and stratify: common, long, empty or malformed, adversarial, and "should decline". Invented inputs are cleaner than real ones and hide formatting failures.
2. **Split once.** Tune on roughly 60%, keep 40% unseen. Look at held-out scores only when choosing whether to ship.
3. **Write the check for each case** as code where possible: exact label, required substring, parsed field, maximum length. Leave judgement to a model grader only for what remains.
4. **Record a baseline with repeats.** Run each case 3-5 times at production settings. A case that flips between runs is unstable, and one pass on it proves nothing.
5. **Read failures and cluster them by cause** before rewriting. Typical clusters: missing context, ambiguous rule, conflicting rules, format drift, capability limit. Only the middle three are prompt problems.
6. **Change one cluster per revision** and compare per case, listing which cases went pass to fail and which went fail to pass. The aggregate can stay flat while five cases swap places.
7. **Ablate at the end.** Delete each instruction in turn and rerun. Drop anything whose removal changes nothing; prompts accumulate rules written for models no longer in use.

## Decisions

| Observation | Do |
|---|---|
| Model lacked a fact it needed | Supply the data; wording will not create it |
| Two rules collide on one input | State which wins and give the reason |
| Output right, wrapper wrong | Constrain the schema instead of adding format pleas |
| Fails on every wording, passes on a stronger model | Capability limit: decompose the task or change model |

How many cases? With 50 cases at an 80% pass rate the 95% interval is about ±11 points, so a 4-point "win" is noise. Paired counts are far more sensitive: if 9 cases improve and 1 regresses, a sign test gives p of about 0.02 even though the totals look close.

## Pitfalls

- **Pasting the failing input into the prompt as an example.** The case now passes by lookup. Move it out of the scoring set or write a sibling case.
- **Tuning at temperature 0 and deploying at the provider default.** Some current model families reject sampling parameters outright, so tune with the exact request production sends.
- **Capital letters and "NEVER" stacked on newer models.** They over-apply such rules and start refusing legitimate variants. A sentence explaining why the rule exists generalises better.
- **Treating formatting as neutral.** Separator and casing changes alone can move accuracy by many points, so reformatting a prompt is a revision and needs a rerun.

## Verify

- The held-out split improves or holds, and every pass-to-fail case has been read by a person.
- Rerunning the winning prompt a second time reproduces the ranking.
- The case file, model identifier, parameters and outputs of the final run are stored next to the prompt.

## References

- [Sensitivity to prompt formatting](https://arxiv.org/abs/2310.11324)
- [A statistical approach to language model evaluations](https://arxiv.org/abs/2411.00640)
- [Building effective agents](https://www.anthropic.com/research/building-effective-agents)
