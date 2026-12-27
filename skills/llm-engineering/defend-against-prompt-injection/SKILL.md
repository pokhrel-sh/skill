---
name: defend-against-prompt-injection
description: Limit what hostile text in web pages, emails, documents or tool output can make an LLM application do, by removing dangerous capability combinations and enforcing policy in code. Use when an assistant reads untrusted content and has tools or private data, when a hidden instruction hijacked an agent, or when a "ignore malicious instructions" prompt is the only defence. Not for content moderation; see implement-llm-guardrails.
license: MIT
metadata:
  subcategory: safety
  technologies: any
  stage: design
  level: senior
  environment: backend service
  tools: none
  outputs: data-flow threat model, capability restrictions, injection test suite
  related: implement-llm-guardrails, secure-mcp-deployments, add-human-approval-gates, design-security-boundaries-and-sandboxing, threat-model-with-stride
  version: '1.0'
  provenance: original
---

# Defend against prompt injection

End state: even when the model fully obeys an attacker's text, the damage is bounded by what the code permits in that context.

## Workflow

1. **Assume the injection succeeds.** No current model or filter stops it reliably. Design from the question "what could it do then?"
2. **Map sources and sinks.** Sources: any text a third party can influence, including file names, calendar titles, code comments, image text, search results, tool descriptions and stored memories. Sinks: sending, writing, paying, executing, fetching a URL, rendering links or images.
3. **Look for three things in one session**: private data, untrusted content, and a way to send data out. Any two are manageable; all three together are an exfiltration path. Remove one.
4. **Track taint in the harness.** Once untrusted content enters, switch the session to a reduced tool set or require approval for sinks. Do this in code from the source of the data, not by asking the model whether something is suspicious.
5. **Constrain the arguments of sinks.** Recipients from the user's contacts, URLs from an allow-list, amounts under a limit, identity from the session.
6. **Close the quiet exits.** Rendered Markdown images leak data in the query string with no click. Block remote images, restrict link domains, set a CSP, and proxy fetches with an egress allow-list. DNS lookups count as egress.
7. **Label and delimit untrusted text**, using the provider's tool-result role and never the system role. This lowers the hit rate; count it as a bonus and not as a control.

## Decisions

| Task | Pattern |
|---|---|
| Summarise or classify untrusted text | A quarantined model with no tools; output limited to an enum or a schema |
| Known action, unknown content | Plan first from the trusted request, then execute the fixed plan. Content can alter values but not steps |
| Many untrusted documents | Process each in its own isolated call, and combine structured results in code |
| Open-ended agent on the web | Sandbox, no credentials, no private data, a person reviews outputs |
| Data must flow to a sink | Capability tracking in an interpreter, as CaMeL does; strongest and costliest |

A schema narrows but does not neutralise: a free-text `summary` field still carries instructions to the next model.

## Pitfalls

- **Detection classifiers as the main barrier.** An attacker can retry until one variant passes. Use them for alerting.
- **"The content comes from our own wiki."** Anyone who can edit a page or file a ticket is an author.
- **Persistence.** Injected text saved to memory, a repository file or a compaction summary fires in later, clean-looking sessions.
- **Confused sub-agents.** The restricted reader returns text, and the privileged parent then follows it. Taint must propagate.
- **Tools with hidden sinks.** A `fetch` tool sends data through its URL, and a code interpreter with network access does everything.

## Verify

- For each sink, write a test in which the model is *replaced by a script* that attempts the malicious call. The harness must refuse it.
- Plant canary secrets in private data, run published and custom injections through every source, and alert on any canary in outbound traffic.
- Rerun the suite with adaptive attempts after each new tool. A new tool is a new source or sink.

## References

- [OWASP LLM01 prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)
- [The lethal trifecta](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/)
- [Design patterns for securing LLM agents](https://arxiv.org/abs/2506.08837)
- [Defeating prompt injections by design (CaMeL)](https://arxiv.org/abs/2503.18813)
