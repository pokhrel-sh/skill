---
name: build-mcp-servers
description: Build a Model Context Protocol server whose tools a model can use reliably, over stdio or stateless streamable HTTP, with typed results, actionable errors and in-memory tests. Use when exposing an internal API to AI assistants, when a stdio server dies with JSON parse errors, when a deployed server answers 421 Invalid Host header, or when retries fail across workers. Not for consuming servers; see build-mcp-clients.
license: MIT
metadata:
  subcategory: mcp-and-skills
  technologies: mcp, python
  stage: implement
  level: mid
  environment: any
  tools: python, npx
  outputs: MCP server, in-memory tests, inspector check in CI
  related: build-mcp-clients, secure-mcp-deployments, design-llm-tool-schemas, execute-tool-calls-robustly, implement-oauth-authorization-code-with-pkce
  version: '1.0'
  provenance: original
---

# Build MCP servers

Check which protocol revision your SDK and target clients speak. Revision 2026-07-28 removed the `initialize` handshake, session ids and server-initiated requests, so tutorials written before it describe a different wire protocol. SDKs adopt revisions on their own schedules.

## Workflow

1. **Design tools around user tasks, not endpoints.** `find_ticket(query, status)` beats five wrappers a model must chain. Return names and ids together so the next call is possible.
2. **Choose the transport.** stdio for something that runs on the user's machine; streamable HTTP for a shared service.
3. **Write it with an official SDK.** This is the Python SDK's v2 API, where `MCPServer` replaced `FastMCP`:

```python
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

TICKETS = {"T-1": {"id": "T-1", "title": "Login fails", "status": "open"}}
mcp = MCPServer("tickets", version="1.0.0")


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def get_ticket(ticket_id: str) -> dict[str, str]:
    """Fetch one ticket by id, for example T-1. Use search first if you only know the title."""
    if ticket_id not in TICKETS:
        raise ToolError(f"No ticket {ticket_id}. Ids look like T-1.")
    return TICKETS[ticket_id]


if __name__ == "__main__":
    mcp.run(transport="stdio")
```

4. **Separate the two error kinds.** Problems the model can fix (bad id, empty range) are tool results with `isError: true` and a hint. Protocol errors are for malformed requests; models recover from them less often.
5. **Keep state out of the process.** On the current revision any request may reach any worker. Return an explicit handle, store it server-side, and bind it to the authenticated user.
6. **Ask mid-call through an input-required result**, not a server-initiated request. The client retries with your `requestState` echoed, so treat that value as attacker-controlled; SDKs seal it.

## Pitfalls

- **Anything printed to stdout corrupts a stdio server.** That includes a stray `print`, a library banner or a progress bar. Log to stderr.
- **421 "Invalid Host header" after deployment** is the SDK's DNS-rebinding guard. Add your hostname to `TransportSecuritySettings(allowed_hosts=...)`. Passing a non-localhost `host=` silences it by accepting every Host and Origin.
- **Confirmations that fail on some retries.** Each worker generated its own sealing key. Give all of them the same `RequestStateSecurity(keys=[...])` and the same server name, because the name is part of the token.
- **Unordered `tools/list` output** breaks clients' prompt caches. Return a fixed order.
- **Annotations are hints.** `read_only_hint` does not enforce anything; permissions belong in the handler.
- **Huge results.** Paginate or return a link; the client pays for each token on every later turn.

## Verify

- An in-memory test, `async with Client(mcp) as c: await c.call_tool("get_ticket", {"ticket_id": "T-1"})`, covers success and `ToolError`.
- `npx @modelcontextprotocol/inspector@latest --cli python server.py --method tools/list --strict` exits 0; code 6 flags a schema that some clients reject. Keep `@latest` or a 2.x pin: on an older Node, a bare `npx` can resolve to a 0.x release that ignores `--strict`.
- Over HTTP with two or more workers, run every multi-step tool 20 times without affinity.
- Give a model ten realistic requests and read which tools it picks.

## References

- [MCP tools specification](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- [Changes in revision 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- [Python SDK deployment](https://py.sdk.modelcontextprotocol.io/run/deploy/)
- [Inspector CLI](https://modelcontextprotocol.io/docs/2026-07-28/tools/inspector/cli)
