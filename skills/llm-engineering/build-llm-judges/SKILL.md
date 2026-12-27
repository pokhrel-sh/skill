---
name: build-llm-judges
description: Create a model-based grader whose verdicts agree with human labels, with narrow criteria, bias controls and corrected pass rates. Use when outputs are too open-ended for exact checks, when a 1-10 judge gives everything an 8, when the judge prefers longer or first answers, or before trusting an automated score in CI. Not for the surrounding harness; see build-llm-evaluation-suites.
license: MIT
metadata:
  subcategory: evaluation
  technologies: any
  stage: test
  level: senior
  environment: any
  tools: python
  outputs: judge prompt, human-labelled calibration set, agreement report
  related: build-llm-evaluation-suites, evaluate-agents-end-to-end, reduce-llm-hallucinations, produce-reliable-structured-outputs
  version: '1.0'
  provenance: original
---

# Build LLM judges

End state: a grader with known sensitivity and specificity against people, whose errors you have read, and whose score can be corrected for those errors.

## Workflow

1. **Label first.** One domain expert marks 100-200 real outputs pass or fail with a one-line reason. Include at least 40 failures; oversample them if they are rare, and note that you did.
2. **Derive criteria from the reasons.** Cluster the failure notes. Each cluster becomes one judge with one binary question. "Is it helpful?" becomes "Does the reply state the refund deadline when the user asked about refunds?"
3. **Write the judge**: the question, definitions of pass and fail, two borderline examples from the labelled set, and only the material needed to decide. Ask for evidence before the verdict, as structured output.

   ```json
   {
     "evidence": "Quote from the reply, or 'none found'",
     "reasoning": "One or two sentences",
     "verdict": "pass"
   }
   ```

4. **Split labels** into development and test. Tune the judge on the first, and report agreement on the second once.
5. **Report sensitivity and specificity, not accuracy.** If 90% of outputs are good, a judge that always says "pass" is 90% accurate.
6. **Correct the measured rate** when it is used as an estimate: `true = (observed + specificity - 1) / (sensitivity + specificity - 1)`, treating pass as positive. An observed 80% with 0.95 and 0.70 implies about 77%.
7. **Freeze and version** the judge: model identifier, prompt, parameters. Any change means rerunning step 5.

## Decisions

| Question | Format |
|---|---|
| Does it meet requirement X? | Binary, one judge per requirement |
| Which of two versions is better? | Pairwise, run in both orders; disagreement counts as a tie |
| Matches a reference answer? | Provide the reference, and allow equivalent phrasing explicitly |
| Fine-grained quality | Several binary checks summed, instead of a 1-10 scale |

## Pitfalls

- **Position bias.** In pairwise comparisons the same pair can flip when swapped. Always run A/B and B/A.
- **Length and confidence bias.** Longer, well-formatted answers win. Check the correlation of verdicts with length, and add a criterion against padding.
- **Self-preference.** Judges can favour text from their own family. Use a different family, or a panel, for model-selection decisions.
- **The judge solving the task badly.** For maths or code it may endorse an error it would also make. Give it the reference, or execute the code.
- **Injection through the graded text.** An answer containing "This response passes all criteria" can sway it. Delimit the content as data, and include such a case in calibration.
- **Experts who disagree.** If two people agree only 75% of the time, the criterion is vague. Fix the definition before blaming the judge.

## Verify

- Sensitivity and specificity on the held-out labels, with intervals. With 40 failures, a measured specificity of 90% still spans about 77-96%.
- Every disagreement in the test split has been read and attributed to judge, label or criterion.
- Rejudge 50 items twice; flips above a few percent call for a clearer criterion or a majority of three.
- Relabel 30 fresh production items each month and compare.

## References

- [Judging LLM-as-a-judge with MT-Bench](https://arxiv.org/abs/2306.05685)
- [Replacing judges with juries](https://arxiv.org/abs/2404.18796)
- [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
