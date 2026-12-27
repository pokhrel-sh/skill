---
name: build-mcp-clients
description: Add Model Context Protocol client support to an AI application, handling old and new protocol revisions, several servers, input-required retries, OAuth and context cost. Use when connecting an agent to third-party MCP servers, when a server returns HeaderMismatch or UnsupportedProtocolVersion, when tool names collide, or when tool definitions fill the context window. Not for writing the server side; see build-mcp-servers.
license: MIT
metadata:
  subcategory: mcp-and-skills
  technologies: mcp
  stage: implement
  level: senior
  environment: any
  tools: npx
  outputs: client integration, era-detection logic, approval flow, compatibility tests
  related: build-mcp-servers, secure-mcp-deployments, manage-large-tool-catalogs, add-human-approval-gates, use-prompt-caching-effectively
  version: '1.0'
  provenance: original
---

# Build MCP clients

Use an official SDK where one exists. The rules below decide whether the integration survives contact with real servers, whether or not the SDK hides the wire format.

## Workflow

1. **Detect the era once per server and cache it.** Servers on 2025-11-25 and earlier expect `initialize`; servers on 2026-07-28 have no handshake.
   - stdio: send `server/discover`. If the reply is an unrecognised error, or nothing arrives before a timeout, fall back to `initialize`.
   - HTTP: send a modern request and read the *body* of a 400. A modern error code means the server is modern and you have a different fault; anything else means try legacy.
2. **Send what the revision requires.** Each modern request carries protocol version, client info and capabilities in `_meta`. HTTP adds `MCP-Protocol-Version`, `Mcp-Method` and, for named operations, `Mcp-Name`, and all must agree with the body.
3. **Namespace tools yourself**, using the configured server entry as the prefix. `serverInfo.name` is self-reported and not unique.
4. **Handle `input_required`.** Show the request to the user, then resend the original call with a *new* JSON-RPC id, the answers, and `requestState` returned byte for byte. Cap the number of rounds.
5. **Gate calls on your own policy.** Server annotations are untrusted, so a "read-only" label cannot waive approval.
6. **Control context cost.** Once definitions pass a few percent of the window, load them on demand through search.

## Decisions

| Code | Meaning | Action |
|---|---|---|
| -32020 | Header and body disagree | Client bug, or a proxy rewriting headers |
| -32021 | A needed client capability was not declared | Declare it only if implemented |
| -32022 | Version unsupported | Pick a common one from `data.supported` |
| 401 | Authorisation needed | Follow `resource_metadata` in `WWW-Authenticate` |

## Pitfalls

- **Falling back on every 400** turns a header mistake into a baffling handshake failure.
- **Trying to resume a dropped stream.** `Last-Event-ID` is gone in the current revision. Reissue with a new id, and only when the tool is safe to repeat.
- **Closing the stream is cancellation** over HTTP. A UI component unmounting can abort a running tool.
- **A missing `resultType`** comes from older servers and means complete.
- **OAuth details that get skipped**: send the `resource` parameter, validate `iss` on the callback, and store credentials per issuer so that one server's token never reaches another.
- **Adding or dropping servers mid-conversation** changes the tool list and invalidates the prompt cache. Append new definitions late, and remove them between conversations.
- **Dynamic Client Registration as the only path.** It is deprecated in favour of client ID metadata documents; keep it as a fallback.

## Verify

- Run a matrix: legacy stdio, modern stdio, legacy HTTP, modern HTTP. Each completes a list and a call, and a restart uses the cached era.
- Two servers that both expose `search` route to the correct one.
- Kill a server mid-call. The user sees an error within the timeout and other servers keep working.
- Compare with `npx @modelcontextprotocol/inspector@latest --cli SERVER_URL --transport http --method tools/list`. If that succeeds where your client fails, the fault is yours.

## References

- [MCP versioning and compatibility](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning)
- [Streamable HTTP transport](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)
- [Multi round-trip requests](https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/mrtr)
- [Client best practices](https://modelcontextprotocol.io/docs/2026-07-28/develop/clients/client-best-practices)
