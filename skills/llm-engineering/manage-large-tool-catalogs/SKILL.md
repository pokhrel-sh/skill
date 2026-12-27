---
name: manage-large-tool-catalogs
description: Keep tool selection accurate and context small when an agent can reach dozens to thousands of tools, using deferred loading, search and namespacing. Use when many MCP servers are connected, when definitions consume tens of thousands of tokens before the first message, when the model picks between look-alike tools, or when toggling tools destroys the prompt cache.
license: MIT
metadata:
  subcategory: tools
  technologies: mcp
  stage: optimize
  level: senior
  environment: backend service
  tools: python, token counter
  outputs: catalogue audit, loading policy, selection benchmark
  related: design-llm-tool-schemas, build-mcp-clients, use-prompt-caching-effectively, manage-agent-context-windows
  version: '1.0'
  provenance: original
---

# Manage large tool catalogues

End state: the model starts with a handful of tools, finds the rest when needed, and adding a server does not lower accuracy on tasks that ignore it.

## Workflow

1. **Audit before engineering.** Count tokens per definition and calls per tool over the last month. Usually a few verbose definitions dominate the cost and a third of the tools were never called. Remove and trim first.
2. **Merge look-alikes.** Four servers each exposing `search` need distinct names and descriptions. Prefix with a server name you assign: MCP's self-reported `serverInfo.name` is not guaranteed unique.
3. **Decide the loading policy** from the table below.
4. **Keep 3-10 tools always loaded**: those used in most sessions, plus the search tool.
5. **Make tools findable.** Search reads names, descriptions and argument names, so include the words users say ("invoice", "bill") and not just internal product names.
6. **Append, never reorder.** Definitions sit at the very front of the prompt. Inserting one there invalidates the entire cached conversation. Use the provider's deferred loading, which places found tools after the cached prefix, or route through one constant `call_tool(name, arguments)`.
7. **Filter by permission before search**, so the model cannot discover a tool it may not use.

## Decisions

| Catalogue | Policy |
|---|---|
| Under about 20 tools and a few thousand tokens | Load all of them |
| Definitions over roughly 10k tokens, or 30-50 tools | Deferred loading with search |
| Distinct job types known at the start | A fixed tool set per agent or route, no search step |
| Results are large and chained | Let the model write code that calls tools, returning only the final value |

Those numbers are provider guidance, not laws: OpenAI suggests fewer than 20 functions at the start of a turn, Anthropic recommends search past about 10k tokens, and the MCP client guide suggests switching at 1-5% of the window. Your own selection benchmark settles it.

Native search is available as OpenAI `tool_search` and Anthropic `tool_search_tool_regex` or `tool_search_tool_bm25`, both marking tools with `defer_loading`. On Anthropic at least one tool must stay non-deferred or the request returns 400.

## Pitfalls

- **Search finds nothing, so the model claims it has no such ability.** State in the system prompt which domains are searchable, and log empty searches as a backlog for better descriptions.
- **A generic `call_tool` wrapper loses schema enforcement.** Validate arguments yourself and return the expected schema on error.
- **Tools changed upstream.** Definitions come from third parties at run time. Pin a hash per definition and review differences before exposing them; a changed description is also an injection route.
- **Disconnecting servers mid-task to save tokens.** History refers to tools that no longer exist, and the cache is lost. Do it between conversations.
- **Measuring only selection.** Search adds a round trip, so check end-to-end latency on short tasks.

## Verify

- Run the same task set with only the needed tools, with all loaded, and with search. Search should be close to the first in accuracy and below the second in tokens.
- Compare the cached-token share before and after a tool is discovered mid-conversation.
- Add an irrelevant 50-tool server and rerun; accuracy holds.

## References

- [MCP client best practices](https://modelcontextprotocol.io/docs/2026-07-28/develop/clients/client-best-practices)
- [Anthropic tool search](https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-search-tool)
- [OpenAI tool search](https://developers.openai.com/api/docs/guides/tools-tool-search)
