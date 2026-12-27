---
name: produce-reliable-structured-outputs
description: Get machine-parseable JSON from a language model using constrained decoding, with schemas that survive provider limits and handling for truncation, refusals and wrong-but-valid values. Use when JSON.parse fails on model output, when a schema returns 400, when fields are invented to satisfy required keys, or when code strips markdown fences from replies. Not for tool parameter design; see design-llm-tool-schemas.
license: MIT
metadata:
  subcategory: prompting
  technologies: json schema
  stage: implement
  level: mid
  environment: any
  tools: python
  outputs: portable output schema, parsing and retry layer, tests
  related: design-llm-tool-schemas, engineer-prompts-against-test-cases, reduce-llm-hallucinations, serve-open-models-with-vllm
  version: '1.0'
  provenance: original
---

# Produce reliable structured outputs

End state: every response is parsed, classified as complete, truncated or refused, and checked against business rules before anything downstream reads it.

## Workflow

1. **Use the provider's schema mode, not a request for JSON.** "JSON mode" guarantees syntax only. Schema modes constrain tokens: OpenAI `text.format` with `strict: true`, Anthropic `output_config.format`, Gemini's response schema, vLLM `structured_outputs`. In vLLM the old `guided_json` field was removed in 0.12.
2. **Write the schema to the common subset** if more than one provider will see it:
   - the root is an object, never `anyOf`;
   - every object sets `additionalProperties: false`;
   - every property is in `required`, and absence is expressed as a nullable type.

   ```json
   {
     "type": "object",
     "properties": {
       "evidence": {"type": "string", "description": "Verbatim sentence the total was read from"},
       "total_cents": {"type": ["integer", "null"], "description": "null if no total is printed"},
       "status": {"type": "string", "enum": ["paid", "unpaid", "unclear"]}
     },
     "required": ["evidence", "total_cents", "status"],
     "additionalProperties": false
   }
   ```

3. **Order properties as the model should think.** Keys are generally generated in schema order, so put evidence or reasoning before the verdict. A verdict first is a guess that the later field then justifies.
4. **Give every closed set an escape value** such as `unclear`, and make unknowns nullable. A constrained decoder must emit something legal; without an exit it emits a plausible lie.
5. **Check the stop reason before parsing.** A token-limit stop yields a prefix, and a refusal arrives as ordinary text that need not match the schema.
6. **Validate again in code**: ranges, lengths, cross-field sums, identifiers that exist. Retry once with the validation error included, then route to a fallback.

## Decisions

| Constraint you want | Where it belongs |
|---|---|
| Field presence, types, small enums | Schema |
| Numeric range, string length | Code. Anthropic rejects `minimum`/`maximum` and accepts `minLength` without enforcing it; Gemini ignores `minLength`/`maxLength` |
| Map with unknown keys | Array of `{key, value}` objects |
| Tree | Flat array whose items carry `parent_id`, unless the provider supports recursive `$ref` |

## Pitfalls

- **OpenAPI-flavoured schemas.** `nullable: true` and custom `x-` keywords come from generators and MCP servers; strict modes may reject them with a 400. Use `"type": ["string", "null"]`.
- **Hundreds of enum values or optional fields.** The compiled grammar explodes and the request fails as too complex, or the first call stalls while it compiles. Split the task or validate the identifier in code.
- **A schema edited per request.** Each variant is recompiled, and on some providers it also invalidates the prompt cache.
- **Tolerant streaming parsers.** They close open braces for you, so a truncated list looks like a short valid one.

## Verify

- Force a tiny output limit in a test and confirm the code reports truncation rather than returning partial data.
- Feed an input that lacks a required fact and confirm `null` or `unclear` comes back.
- Track parse failures, semantic validation failures and refusals as three separate counters.

## References

- [OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- [Anthropic schema rules](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/schema-rules)
- [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output)
