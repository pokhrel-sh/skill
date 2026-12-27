---
name: secure-mcp-deployments
description: Secure Model Context Protocol servers and the clients that install them, covering token audience, proxy consent, SSRF in discovery, local server isolation and changed tool definitions. Use when putting an MCP server on the internet, reviewing a third-party server before rollout, when a server forwards the caller's token upstream, or when a tool description contains instructions. Not for injection through ordinary content; see defend-against-prompt-injection.
license: MIT
metadata:
  subcategory: mcp-and-skills
  technologies: mcp, oauth
  stage: design
  level: senior
  environment: any
  tools: curl
  outputs: threat notes, authorisation config, approved server list with pinned versions
  related: build-mcp-servers, defend-against-prompt-injection, prevent-ssrf, evaluate-third-party-dependencies, design-security-boundaries-and-sandboxing
  version: '1.0'
  provenance: original
---

# Secure MCP deployments

Two separate jobs: protecting a server you host, and protecting users from servers they install. Work out which apply before starting.

## Workflow

**A server you host**

1. Publish protected resource metadata, and answer unauthenticated calls with 401 and a `WWW-Authenticate` header that names it.
2. **Accept only tokens issued for this server.** Validate audience, issuer, expiry and scope on each request.
3. **Never pass the caller's token to a downstream API.** The specification forbids it. Obtain a separate token through exchange or the server's own credentials, and authorise the end user yourself.
4. Start with minimal scopes, and challenge for more when a tool needs them. A single `full-access` scope makes one stolen token a total loss.
5. Validate `Origin` and answer 403 when it is wrong. Bind development servers to `127.0.0.1`.
6. Treat state handles as references, never as proof of identity. Make them random and expiring, and check the owner at each use.

**Servers your users install**

7. Keep an approved list with exact versions and hashes. A command such as `npx -y some-server` runs whatever was published this morning, with the user's full privileges.
8. Run each one in a container or sandbox with named directories and an outbound allow-list.
9. **Hash tool definitions at approval time** and ask again when they change. A harmless tool can be redefined after it is trusted.
10. Show the complete, untruncated launch command before a one-click install proceeds.

## Decisions

| Combination in one session | Response |
|---|---|
| Private data, untrusted content, and any way to send data out | Split into sessions, or require approval on the sending tool |
| Two servers, one of them unvetted | Assume its descriptions can steer calls to the other |
| Proxy using a single static client id upstream | Record consent per client before redirecting. Otherwise an existing upstream cookie lets an attacker's client skip it |

## Pitfalls

- **Clients fetch URLs that servers supply** during OAuth discovery. Require HTTPS, block private and link-local ranges such as `169.254.169.254`, and re-check after each redirect and DNS lookup.
- **Reading only the README.** The model sees descriptions, parameter docs and results, all of which can carry instructions. Dump `tools/list` and read it in full.
- **Secrets in tool arguments or `x-mcp-header` fields** end up in proxy logs and transcripts. Stdio servers should take credentials from the environment.
- **Unsigned `requestState`.** The client can alter it. Seal it, and bind it to the user, the request and an expiry.
- **"It only listens on localhost."** A web page can reach it through DNS rebinding unless Host and Origin are checked.

## Verify

- Present a valid token minted for a *different* audience: 401.
- Send `Origin: https://evil.example`: 403.
- User B replays user A's state handle and is refused.
- Change one word in a tool description on a test server. The client asks for approval again.
- From inside the sandbox, reading `~/.ssh` and connecting to an unlisted host both fail.
- Search downstream API logs for the client's token. There are no hits.

## References

- [MCP authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
- [MCP security best practices](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices)
- [Local server security](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/local-server-security)
