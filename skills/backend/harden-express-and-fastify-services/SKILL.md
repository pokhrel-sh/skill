---
name: harden-express-and-fastify-services
description: Harden Node HTTP services on Express 5 or Fastify 5 with proxy trust, timeouts, body limits, schemas, error handling and safe process exit. Use when intermittent 502s appear behind a load balancer, when req.body is undefined after an upgrade, when rate limits hit all users together, when secrets leak in responses, or when a service goes public. Not for finding slow code; see diagnose-node-event-loop-blocking.
license: MIT
metadata:
  subcategory: frameworks
  technologies: nodejs, express, fastify
  stage: implement
  level: mid
  environment: backend service
  tools: node, curl, load generator
  outputs: hardened server configuration, error handler, abuse tests
  related: diagnose-node-event-loop-blocking, coordinate-graceful-shutdown, structure-nestjs-modules-and-providers, implement-distributed-rate-limiting, prevent-csrf
  version: '1.0'
  provenance: original
---

# Harden Express and Fastify services

End state: hostile or broken clients meet a limit at every stage, errors never expose internals, and the proxy and the server agree on addresses and timeouts.

## Workflow

1. **Make keep-alive outlast the proxy.** Node closes idle sockets after 5 seconds, while an AWS ALB reuses them for 60. The balancer then sends a request on a socket that is closing, and the client sees a 502. Fastify already uses 72 seconds.

   ```javascript
   const server = app.listen(port);
   server.keepAliveTimeout = 65_000;
   server.headersTimeout = 66_000;
   ```

2. **Set request timeouts.** Node allows 300 seconds to receive a request. Fastify sets `requestTimeout` to `0`, which means *no limit*; give it a value such as 30,000 if no buffering proxy is in front.
3. **Trust exactly your proxies.** `trust proxy: 1` (Express) or a CIDR list in `trustProxy` (Fastify). With `true`, clients choose their own IP by sending `X-Forwarded-For`. With `false`, every user shares the proxy's address and one abuser rate-limits everybody.
4. **Limit bodies per route.** Defaults are 100 kB for `express.json()` and 1 MiB for Fastify. Raise the limit on the upload route only.
5. **Validate input and shape output.** In Fastify, attach JSON Schemas for body, query *and response*; the response schema drops undeclared fields, which stops a new database column from leaking. In Express, use a schema library in both places.
6. **Have one error handler** that logs the full error with a request ID and returns a generic body for 5xx. Set `NODE_ENV=production`, otherwise Express returns stack traces.
7. **Exit on `uncaughtException` and `unhandledRejection`**: log, stop accepting, drain briefly, exit non-zero. Continuing runs with unknown state.
8. **Add headers and limits**: Helmet, an explicit CORS origin list, and rate limits with a shared store.

## Decisions

- **Express or Fastify for a new service?** Fastify when schema validation, serialisation and logging should be built in; Express when existing middleware matters more.
- **Terminate slow clients at the proxy or in Node?** At the proxy, if it buffers requests. If Node is exposed directly, the timeouts above are your only protection.

## Express 5 behaviour changes

- `req.body` is `undefined`, not `{}`, when nothing parsed it, so destructuring throws.
- `req.query` is a read-only getter, and the default parser is now "simple": `?a[b]=1` no longer nests.
- `express.urlencoded()` defaults to `extended: false`.
- Wildcards need names: `/*splat`, whose value is an array.
- `express.static` ignores dotfiles, so `/.well-known` returns 404 until you allow it.
- Rejected promises now reach the error handler, so remove double-handling wrappers.

## Pitfalls

- **Fastify hooks are encapsulated.** An auth hook registered inside a plugin protects only that plugin's routes; siblings stay open. Wrap it with `fastify-plugin`, or register it at the root.
- **Fastify's validator edits input.** It coerces types and strips extra properties when the schema has `additionalProperties: false`, instead of rejecting them. Set `removeAdditional: false` if clients should see an error.
- **`handlerTimeout` is cooperative.** The client gets a 503 while your code continues. Pass `request.signal` to database and HTTP calls.
- **`origin: true` with credentials** in CORS reflects any site, which amounts to no protection.

## Verify

- Run a load test through the real balancer for longer than its idle timeout, with pauses, and count 502s before and after.
- Send headers one byte at a time and check that the connection is cut on schedule.
- `curl -H "X-Forwarded-For: 1.2.3.4"` from outside; the logged address must not be `1.2.3.4`.
- Trigger an error in each route type; no body contains a stack, SQL or path.
- Request a protected route from each plugin without credentials.

## References

- [Express 5 migration guide](https://expressjs.com/en/guide/migrating-5.html)
- [Express behind proxies](https://expressjs.com/en/guide/behind-proxies.html)
- [Fastify server options](https://fastify.dev/docs/latest/Reference/Server/)
- [Node.js HTTP server timeouts](https://nodejs.org/api/http.html#serverkeepalivetimeout)
