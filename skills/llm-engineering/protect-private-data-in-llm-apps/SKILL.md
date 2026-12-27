---
name: protect-private-data-in-llm-apps
description: Control personal and confidential data across prompts, retrieval, logs, vendors, memory and fine-tuning in LLM products. Use when customer data is sent to a model provider, when traces store full conversations, when a user could see another tenant's documents, when a deletion request must cover AI features, or when redaction makes answers useless. Not for the legal assessment itself; see conduct-privacy-impact-assessment.
license: MIT
metadata:
  subcategory: safety
  technologies: any
  stage: design
  level: senior
  environment: backend service
  tools: python
  outputs: data-flow inventory, minimisation layer, retention settings, leak tests
  related: defend-against-prompt-injection, pseudonymize-and-tokenize-data, conduct-privacy-impact-assessment, build-agent-memory, implement-llm-guardrails
  version: '1.0'
  provenance: original
---

# Protect private data in LLM apps

End state: you can list every place a customer's text rests after one request, each with a purpose, a retention period and a deletion method, and one tenant's data cannot reach another's prompt.

## Workflow

1. **Trace one real request to rest.** Follow the text through gateway logs, tracing vendor, provider storage, response cache, prompt cache, vector index, memory store, evaluation datasets, analytics and error reports. Tracing tools and exported evaluation files are the usual surprise.
2. **Remove before you redact.** Send only the fields the task needs. A ticket summariser rarely needs the address block or the raw email headers.
3. **Tokenise what must keep its identity.** Replace values with typed, consistent placeholders (`[PERSON_1]`, `[ORDER_2]`), keep the map server-side for the request, and restore in the output. Consistency lets the model reason about who did what; deleting text breaks it.
4. **Block secrets and payment data outright** with checksummed patterns (Luhn for cards, prefixes for API keys). These need near-perfect recall and context does not matter.
5. **Set the provider's data controls deliberately**: training use, retention period, region, zero-retention eligibility. These can differ by *endpoint, feature and model*, so check the ones you call. File uploads, stored conversations, batch and hosted agents commonly keep data when plain inference does not.
6. **Enforce access before retrieval** with the requesting user's permissions, not the service account's.
7. **Shrink logs.** Store metadata by default; keep content sampled, redacted, access-controlled and short-lived.
8. **Wire deletion** by subject id across all stores in step 1, including derived summaries and embeddings.

## Decisions

| Situation | Approach |
|---|---|
| Names irrelevant to the task | Drop them |
| Needed to phrase the reply | Placeholder and restore |
| Needed for reasoning (age, postcode) | Generalise to a band or region |
| Too sensitive for any vendor | Self-hosted model, or do not build it |
| Fine-tuning data | Remove identities permanently. A model cannot reliably unlearn, so deletion may mean retraining |

## Pitfalls

- **Trusting named-entity recognition alone.** It misses unusual names, other languages, and identities implied by details. Measure recall on your own text by entity type.
- **Embeddings regarded as anonymous.** Text can be partly reconstructed from vectors, so they inherit the classification of their source.
- **Semantic response caches.** A cached answer for "what is my balance" served to the next person who asks. Key by user, or exclude personal routes.
- **Personal data in tool or JSON schemas.** Schemas may be cached apart from message content under different protections.
- **System prompt used as a vault.** Anything there can be extracted. Keep credentials out entirely.

## Verify

- Seed synthetic people with unique marker strings, exercise every feature, then search all stores and vendor consoles for the markers.
- With two tenants, attempt cross-access through questions, citations, memory and cache timing.
- Execute a deletion request end to end and search again, including backups policy.
- Legal basis, transfers and processor terms have been signed off by privacy counsel. This skill does not replace that.

## References

- [OWASP sensitive information disclosure](https://genai.owasp.org/llmrisk/llm022025-sensitive-information-disclosure/)
- [Presidio analyzer](https://microsoft.github.io/presidio/analyzer/)
- [OpenAI data controls by endpoint](https://developers.openai.com/api/docs/guides/your-data)
- [Anthropic data retention by feature](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention)
