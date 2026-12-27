---
name: implement-server-sent-events
description: Stream one-way updates over HTTP with Server-Sent Events, including resume by Last-Event-ID, proxy buffering, heartbeats and permanent-close traps. Use when events arrive in bursts behind nginx, EventSource stops reconnecting after a deploy, a seventh tab hangs, or tokens and progress must stream to a browser. Not for client-to-server messaging; see scale-websocket-servers.
license: MIT
metadata:
  subcategory: realtime
  technologies: http, sse, nginx, javascript
  stage: implement
  level: mid
  environment: backend service, browser
  tools: curl
  outputs: event stream endpoint, proxy configuration, resume test
  related: scale-websocket-servers, enable-http2-and-http3, configure-nginx-reverse-proxy, implement-backpressure, coordinate-graceful-shutdown
  version: '1.0'
  provenance: original
---

# Implement Server-Sent Events

End state: events reach the browser within the latency you intend through the real proxy chain, a dropped connection resumes from the last event, and deploys do not silence clients.

## When SSE is the right choice

Choose it when only the server pushes: progress, notifications, token streaming, live dashboards. It is plain HTTP, so cookies, tracing and gateways keep working. Prefer WebSocket for frequent client messages or binary data, and polling when updates come less than about once a minute.

## Workflow

1. **Send the right response**: status 200, `Content-Type: text/event-stream`, `Cache-Control: no-cache`, and flush after each event.
2. **Frame events exactly.** Fields end with a newline, and a blank line dispatches. Split payloads containing newlines into several `data:` lines, or encode JSON on one line.

   ```text
   retry: 3000

   id: 81723
   event: order.updated
   data: {"order":"o_19","status":"packed"}

   : heartbeat

   ```

3. **Make `id` resumable.** Use a position in a durable log. On reconnect the browser sends `Last-Event-ID`; replay from there, and if it is older than retention, send a `reset` event telling the client to refetch.
4. **Accept the same position as a query parameter.** The header exists only on automatic reconnects. After a page reload the client must supply the value itself.
5. **Heartbeat with a comment line** about every 15 seconds. It defeats idle timeouts and makes the server's write fail when the peer has gone, which is often the only disconnect signal.
6. **Turn off buffering per response** with `X-Accel-Buffering: no` for nginx, and exclude `text/event-stream` from compression middleware, which holds bytes until its window fills.
7. **Serve over HTTP/2 or newer.** Browsers allow about six HTTP/1.1 connections per origin across all tabs, so the seventh stream, and every ordinary request after it, just waits.

## Pitfalls

- **An error status ends reconnection for good.** `EventSource` retries network failures, but a 502, 401 or wrong content type is fatal: `readyState` becomes 2 and stays there. During a deploy that means silent dashboards. Listen for `error`, check for `CLOSED`, and rebuild the object with jittered backoff.
- **Finishing normally causes a loop.** When the server closes a completed stream, the browser reconnects and starts again. Send a `done` event on which the client calls `close()`, or answer the reconnect with 204.
- **No custom headers.** Native `EventSource` cannot send `Authorization`. Use the session cookie, or a fetch-based reader, which must then reimplement reconnection and `Last-Event-ID`. Tokens in the URL end up in access logs.
- **An `id:` line with an empty value** clears the stored position, so the next reconnect starts from nothing.
- **Thread-per-request servers** pin one worker per open stream. A few hundred viewers can exhaust the pool while CPU idles.
- **Graceful shutdown hangs** waiting for endless responses. End streams explicitly on SIGTERM.

## Verify

- `curl -N -H "Accept: text/event-stream" "$URL"` against the public hostname prints events one at a time. Compare with a direct call to the pod to find the hop that buffers.
- Drop the network for 10 seconds while events flow. After reconnecting, the received ids are contiguous.
- Return a 503 for one reconnect attempt. The page recovers without a reload.
- Close the tab. The server logs the disconnect within one heartbeat interval and releases its subscription.

## References

- [HTML Standard: server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html)
- [nginx proxy_buffering and X-Accel-Buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering)
- [MDN: using server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events)
