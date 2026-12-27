---
name: manage-prompt-versions
description: Version prompts together with model, parameters, tools and schema so any production output can be traced, compared and rolled back. Use when nobody knows which prompt produced a bad answer, when prompts are edited in a dashboard without review, when a model alias changed behaviour overnight, or when setting up staged prompt releases.
license: MIT
metadata:
  subcategory: prompting
  technologies: any
  stage: maintain
  level: mid
  environment: backend service
  tools: git
  outputs: versioned prompt bundle, release process, trace fields
  related: engineer-prompts-against-test-cases, build-llm-evaluation-suites, use-prompt-caching-effectively, implement-canary-analysis, manage-feature-flag-lifecycle
  version: '1.0'
  provenance: original
---

# Manage prompt versions

End state: given a response identifier, you can reproduce the exact request that made it, and you can revert its behaviour without a code deploy or a hunt through chat history.

## Workflow

1. **Define the unit of versioning as a bundle**, because each part changes behaviour on its own: template text, model identifier, sampling and reasoning settings, tool definitions, output schema, few-shot set, and the retrieval configuration version.
2. **Store bundles as files in the repository** and address them by content hash. A human label such as `refund-triage@14` is an alias for a hash, never the identity.

   ```yaml
   name: refund-triage
   version: 14
   model: ${REFUND_TRIAGE_MODEL}
   params: {max_output_tokens: 800}
   template: refund_triage.v14.txt
   tools: [lookup_order@3]
   output_schema: refund_decision.v2.json
   eval: {suite: refund-core, min_pass_rate: 0.92}
   ```

3. **Render deterministically.** Fail on missing variables rather than substituting an empty string, and escape delimiters in user values. Snapshot-test the rendered bytes for two or three inputs so a refactor that moves whitespace shows up in review.
4. **Log on every call**: bundle hash, the model string returned in the response (not just the one requested), rendered-input hash, token usage, stop reason. Keep raw text under your privacy retention rules, separately from the trace.
5. **Gate merges on the bundle's evaluation suite**, reporting cases that flipped, not only the mean.
6. **Release by percentage, keyed on conversation id.** Switching mid-conversation mixes two instruction sets over one history and also discards the prompt cache.
7. **Keep the previous bundle warm** until the new one has seen a full traffic cycle, including weekend and month-end inputs.

## Decisions

| Need | Choose |
|---|---|
| Engineers own prompts | Files in git, shipped with the service |
| Non-engineers edit daily | A registry that writes back to git through a pull request |
| Revert in seconds | Pointer in a config store to an immutable hash; cache the last good bundle locally so a registry outage does not stop traffic |
| Provider offers alias and dated or pinned identifiers | Pin in production, run the suite nightly on the alias to see what is coming |

## Pitfalls

- **Rolling back text but not the schema.** Version 13 of the prompt with version 14's parser fails in ways that look like model regressions.
- **Model retirement dates.** A pinned identifier eventually returns errors. Track the provider's deprecation page as a dated work item.
- **Prompt text concatenated across modules.** No file contains the real prompt, so diffs review clean while the rendered result changes. The snapshot test is what catches this.
- **Shared fragments edited in place.** A "tone" include used by nine prompts is nine releases; bump and evaluate each dependent.

## Verify

- Choose a random production trace from last week and regenerate its rendered request byte for byte.
- Perform a rollback drill and time it from decision to the first request carrying the old hash.
- Confirm dashboards can split error rate, cost and feedback by bundle hash.

## References

- [Anthropic model deprecations](https://platform.claude.com/docs/en/about-claude/model-deprecations)
- [OpenAI deprecations](https://developers.openai.com/api/docs/deprecations)
- [OpenAI evaluation guide](https://developers.openai.com/api/docs/guides/evals)
