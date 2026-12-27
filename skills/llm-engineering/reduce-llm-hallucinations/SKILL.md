---
name: reduce-llm-hallucinations
description: Lower the rate of unsupported claims by classifying how answers go wrong, supplying evidence, permitting abstention and checking claims against sources. Use when a model invents citations, policies, API names or numbers, when it answers questions the documents do not cover, or when "do not make things up" had no effect. Not for retrieval that returns the wrong passages; see diagnose-poor-rag-answers.
license: MIT
metadata:
  subcategory: prompting
  technologies: any
  stage: debug
  level: senior
  environment: any
  tools: python
  outputs: error taxonomy, grounded prompt, claim checker, abstention metrics
  related: build-retrieval-augmented-generation, diagnose-poor-rag-answers, build-llm-judges, produce-reliable-structured-outputs, implement-llm-guardrails
  version: '1.0'
  provenance: original
---

# Reduce LLM hallucinations

End state: unsupported claims are measured per answer, each kind has a specific control, and abstaining is a tracked outcome with its own target.

## Workflow

1. **Label 100 bad answers by cause.** The fixes differ completely:

   | Type | Sign | Control |
   |---|---|---|
   | Evidence absent | Nothing in context supports the claim | Retrieve it, or abstain |
   | Evidence ignored | Context contradicts the answer | Shorten and reorder context, quote first |
   | False premise | The question assumes something untrue | Instruct to check the premise; add such cases |
   | Fabricated reference | Plausible URL, citation or function | Generate from a list of valid identifiers |
   | Arithmetic or counting | Numbers do not reconcile | Compute in code or a tool |
   | Forced by schema | Required field, no data | Nullable field |

2. **Set the abstention rule in terms of evidence**: "If the passages do not state it, say which information is missing." This works better than asking the model to be accurate, since it already believes it is.
3. **Extract before answering.** For long inputs, have the model copy the relevant sentences verbatim, then answer only from those.
4. **Make citations checkable.** Require passage identifiers from the supplied set plus the quoted span, then verify in code that the identifier exists and the normalised quote is a substring of that passage. This catches fabrication without a second model. Provider citation features return source locations for you, but may be incompatible with schema-constrained output.
5. **Check entailment for what remains.** Split the answer into atomic claims and ask a judge, claim by claim, whether the cited passage supports it. Judging a whole paragraph lets one false clause hide among true ones.
6. **Decide what happens to an unsupported claim**: drop the sentence, regenerate once with the claim named, or hand over to a person. Pick per risk, not globally.

## Pitfalls

- **Using the model's stated confidence as a filter.** Self-reported percentages cluster high and track badly. Agreement across several samples is more informative, though it misses errors the model makes consistently.
- **Lowering temperature.** It makes the same wrong answer repeatable. Some current models do not accept the setting at all.
- **Rewarding only correctness.** If your evaluation scores a wrong answer and an abstention both as zero, tuning selects for guessing. Score wrong answers below abstentions.
- **Judging against world knowledge.** A claim can be true and still unsupported by your documents. For a policy assistant that is a failure; say so in the rubric.
- **Over-correction.** Strong abstention wording makes the model refuse questions it could answer. Watch both rates together.

## Verify

- Report three numbers on a set mixing answerable and deliberately unanswerable questions: correct, wrong, abstained, split by group. Unanswerable items should be at least a quarter.
- Swap a key fact in the supplied passage (change 30 days to 45). The answer must follow the passage; if it does not, the model is answering from memory.
- The quote check runs on live traffic and its failure rate is graphed per prompt version.

## References

- [Anthropic guidance on reducing hallucinations](https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/reduce-hallucinations)
- [Anthropic citations](https://platform.claude.com/docs/en/build-with-claude/citations)
- [Lost in the middle](https://arxiv.org/abs/2307.03172)
