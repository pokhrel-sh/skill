---
name: tune-http-client-connection-pools
description: Size and time out HTTP client connection pools so requests reuse connections without queueing or hitting stale sockets. Use when seeing "socket hang up", ECONNRESET on idle connections, NoHttpResponseException, pool timeout errors, thousands of TIME_WAIT sockets, or latency that includes a TLS handshake on each call. Not for database pools; see pool-postgresql-connections-with-pgbouncer.
license: MIT
metadata:
  subcategory: http
  technologies: http, go, java, nodejs, python
  stage: optimize
  level: mid
  environment: backend service
  tools: ss, tcpdump, client metrics
  outputs: pool settings with reasoning, reuse and wait-time metrics
  related: diagnose-tcp-connection-problems, propagate-timeouts-and-deadlines, implement-retries-with-backoff-and-jitter, pool-postgresql-connections-with-pgbouncer, configure-nginx-reverse-proxy
  version: '1.0'
  provenance: original
---

# Tune HTTP client connection pools

End state: more than about 95% of calls in steady state reuse a connection, time waiting for the pool is measured, and the client always retires idle connections before the server does.

## Discover

Find the values in force; most problems are defaults nobody chose.

| Client | Default that surprises |
|---|---|
| Go `net/http` | `MaxIdleConnsPerHost` is 2, so bursts to one host keep closing connections. No limit on active ones, and `http.Client.Timeout` is unlimited |
| Python `requests` | Module-level `requests.get` builds a new session, hence a new connection, for every call |
| Python `httpx` | 100 connections, 20 kept alive, idle expiry 5 s |
| Java `HttpClient` | Unbounded HTTP/1.1 idle cache, 30 s idle time in JDK 21 |
| Node `http` | Global agent keeps connections alive since Node 19; older versions open a new one each time |

Then find the idle timeout of whatever answers: 60 s on an AWS ALB by default, 75 s on nginx, and only 5 s on a Node HTTP server in releases before 27.

## Workflow

1. **Share one client per process.** Creating a client inside the handler is the commonest cause of zero reuse.
2. **Size active connections from Little's law**: peak requests per second × p99 latency in seconds, plus headroom. 200 rps at 150 ms needs 30, so start at 45. Multiply by replica count and check that the upstream can hold the total.
3. **Set idle connections close to the active limit** for a host you call constantly. A small idle limit with a large active one produces continual churn.
4. **Make the client's idle timeout shorter than the server's**, with several seconds of margin. This removes most resets.
5. **Bound the wait for a free connection** separately from the request timeout. It should fail quickly, since a long queue here means the upstream is already slow.
6. **Cap total connection lifetime** (a few minutes) so that DNS changes and new backends are noticed. In Go, call `CloseIdleConnections` periodically, as there is no lifetime setting.
7. **Export metrics**: new connections per second, in use, idle, and wait time. In Go, `httptrace.GotConnInfo.Reused` gives the reuse rate directly.

## Decisions

- **Reset on a reused connection, before any response byte:** safe to retry once for idempotent requests. For POST, retry only with an idempotency key; the server may have processed it.
- **HTTP/2 upstream:** the pool often collapses to one connection, limited by the server's concurrent stream setting (commonly 100 to 250). Behind an L4 load balancer that pins all traffic to one backend. Use several connections or an L7 balancer.
- **Pool exhausted:** look at upstream latency before raising the limit. A larger pool on a slow dependency adds load to the thing that is failing.

## Pitfalls

- **An unread body prevents reuse.** In Go, read to EOF *and* close it. In Java, consume or cancel the stream. Error paths that return early on a non-200 are where this leaks.
- **Keep-alive races cannot be eliminated**, only made rare. The server's FIN can cross your request on the wire.
- **`IdleConnTimeout` is not a request timeout**, and neither covers the other.
- **Serverless freezes** suspend timers, so a thawed function reuses a socket that died long ago. Retry the first call.

## Verify

- Under steady load, `ss -tan state time-wait dst $UPSTREAM_IP | wc -l` on Linux stops growing. On macOS use `netstat -an -p tcp | grep -c TIME_WAIT`.
- Send one request, wait past the server's idle timeout, send another: no error, and a new connection appears.
- Slow the upstream tenfold in a test. Callers get the pool-wait error within the bound, and memory stays level.

## References

- [Go net/http Transport](https://pkg.go.dev/net/http#Transport)
- [HTTPX resource limits](https://www.python-httpx.org/advanced/resource-limits/)
- [Java HTTP client properties](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/module-summary.html)
- [Node.js HTTP agent](https://nodejs.org/api/http.html#class-httpagent)
