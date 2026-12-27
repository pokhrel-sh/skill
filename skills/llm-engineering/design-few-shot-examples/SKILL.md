---
name: design-few-shot-examples
description: Choose, order and format demonstrations so a model learns the decision boundary instead of copying surface features. Use when a classifier prompt favours one label, when outputs echo example wording or length, when adding examples made results worse, or when instructions alone cannot convey a style. Not for general prompt iteration; see engineer-prompts-against-test-cases.
license: MIT
metadata:
  subcategory: prompting
  technologies: any
  stage: design
  level: mid
  environment: any
  tools: python
  outputs: example set, selection rule, ablation results
  related: engineer-prompts-against-test-cases, produce-reliable-structured-outputs, use-prompt-caching-effectively, fine-tune-llms-with-lora
  version: '1.0'
  provenance: original
---

# Design few-shot examples

End state: a small demonstration set in which each example teaches something the others do not, and removing any one of them costs measurable accuracy.

## Workflow

1. **Run zero-shot first and keep the failures.** Examples should target those failures. If the zero-shot failures come from missing facts, demonstrations will not help.
2. **Pick boundary pairs.** Two near-identical inputs with different labels teach the rule; five easy inputs teach only the format. For each confusable class pair, include one minimal contrast.
3. **Balance labels and scramble order.** Models lean towards labels that are frequent in the examples and towards the most recent one. With three classes, use equal counts and avoid ending on a run of the same class.
4. **Match production shape exactly.** Same field names, delimiters, typical input length and noise. Clean 20-word examples followed by a 900-word email teach the model that long inputs are unusual.
5. **Vary what must not be learned.** Change names, lengths, topics and phrasing across examples so the only constant is the behaviour you want. If all sample answers are two sentences, every answer will be.
6. **Include a decline or empty case.** Without one the model infers that an answer always exists.
7. **Test order sensitivity.** Score three random permutations. A spread larger than your target improvement means the set is unstable; add contrast instead of hunting for a lucky order.

## Decisions

| Situation | Approach |
|---|---|
| Format or tone is the problem | 1-3 examples, or a schema if the format is structural |
| Subtle taxonomy | 2-4 per confusable pair, plus the written rule |
| Many classes or domains | Retrieve the nearest labelled examples per request |
| Beyond a few dozen examples and stable volume | Compare against fine-tuning on the same data |
| Reasoning model at higher effort | Start with none. Worked solutions can restrict it to a worse method |

Static examples belong in the cached prefix. Retrieved ones change per request, so place them after the last cache breakpoint; the accuracy gain must cover the lost cache discount.

## Pitfalls

- **Labels copied from the model's own earlier output.** They lock in its present mistakes. Have a person confirm each demonstration, since one wrong label in five is 20% of the evidence.
- **Retrieved examples drawn from the evaluation set.** Nearest-neighbour lookup then returns the answer itself. Exclude by source document, not just by identical text.
- **Demonstrations that contradict the instructions.** The model usually follows the demonstration. When a rule changes, grep the examples too.
- **Personal data in examples.** They ship in every request and can surface verbatim in answers to unrelated users.
- **Examples as fake chat turns with real tool names.** Some models treat them as actual history. Wrap them in a clearly labelled block unless the provider documents the turn format.

## Verify

- Leave-one-out: score the set without each example. Delete those that do not matter.
- Compare predicted label frequencies with the true distribution on held-out data; a skew towards the final example's class shows recency bias.
- Search outputs for distinctive phrases from the demonstrations. Any hit on an unrelated input is leakage.

## References

- [Overcoming few-shot prompt order sensitivity](https://arxiv.org/abs/2104.08786)
- [Sensitivity to spurious prompt features](https://arxiv.org/abs/2310.11324)
