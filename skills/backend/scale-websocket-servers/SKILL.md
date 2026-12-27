---
name: scale-websocket-servers
description: Run WebSocket fleets across many nodes with fan-out, resumable delivery, slow-client handling and deploys that do not trigger reconnect storms. Use when connections drop at 60 seconds, code 1006 floods the logs, messages are lost after reconnect, memory climbs with connection count, or each deploy causes a thundering herd. Not for one-way streams; see implement-server-sent-events.
license: MIT
metadata:
  subcategory: realtime
  technologies: websocket, redis, nodejs, nginx
  stage: operate
  level: senior
  environment: backend service
  tools: load generator, ss
  outputs: connection architecture, drain procedure, load test
  related: implement-server-sent-events, build-chat-messaging-platform, implement-backpressure, coordinate-graceful-shutdown, configure-nginx-reverse-proxy
  version: '1.0'
  provenance: original
---

# Scale WebSocket servers

End state: any node can vanish and its clients resume elsewhere without gaps, a stalled client cannot exhaust memory, and a deploy produces a flat reconnect rate.

## Workflow

1. **Separate connection state from session state.** The node holds the socket. Subscriptions, last delivered sequence and presence live where another node can rebuild them.
2. **Fan out through a bus.** Publish to the bus and let each node deliver to its local sockets. Redis pub/sub is at-most-once: a node that blinks loses messages with no error. Treat it as a doorbell and keep the durable copy in a log or table.
3. **Number messages per channel.** The client reconnects with its last sequence, and the server replays from the log or answers "too old, refetch". This makes loss at the bus, the node and the network recoverable by one mechanism.
4. **Heartbeat below the shortest idle timeout.** AWS ALB and nginx `proxy_read_timeout` both default to 60 seconds, so ping every 20 to 30. Browser JavaScript cannot send or observe protocol pings, so client-side dead-peer detection needs an application message.
5. **Authenticate and check `Origin` at the upgrade.** CORS does not apply to WebSockets, so cookie authentication without an origin allowlist permits cross-site hijacking. The browser API cannot set headers: use the cookie, or a single-use short-lived ticket. Recheck authorisation on a timer, since a socket outlives its token.
6. **Bound each send queue.** Watch the per-socket buffer (`bufferedAmount` in Node's `ws`). Beyond the limit, coalesce state updates, or close the socket and let resume repair it.
7. **Drain on deploy**: stop accepting, then close sockets spread across a window with code 1012. Clients back off with full jitter from the first attempt, not only after a failure.

## Sizing traps

- **File descriptors and ports.** Raise `nofile`. Between one proxy address and one backend address and port, Linux's default ephemeral range allows about 28,000 connections. Add backend ports or addresses before blaming the application.
- **Compression.** `permessage-deflate` keeps a zlib context per connection, and the `ws` library disables it on servers by default because of memory cost and fragmentation. Enable it only after measuring with your payloads.
- **Message size.** `ws` accepts 100 MiB by default. Set `maxPayload` to what the protocol needs.
- **Autoscaling.** New nodes attract only new connections. Scale out early on connection count, and rebalance by gradually closing sockets on full nodes.

## Pitfalls

- **1006 is not a server code.** It means the closing frame never arrived: proxy timeout, crash, or a rejected handshake whose HTTP status browsers hide. Look at the proxy log for the same instant.
- **Sticky sessions mistaken for scaling.** They are needed only for multi-request transports such as Socket.IO long-polling. They do nothing for cross-node delivery.
- **Presence by connect and disconnect events** leaves ghosts when a node dies. Use expiring keys refreshed by heartbeats.
- **Broadcasting by serialising per client.** Encode once per message and write the same buffer.

## Verify

- `kill -9` a node carrying traffic. Clients resume, and a per-channel sequence audit shows no gap or duplicate.
- Pause one client with SIGSTOP while its channel is busy. Its queue hits the cap and closes, and node memory stays flat.
- Deploy under a representative connection count. The upgrade rate and authentication latency stay within normal peaks.
- Connect with a foreign `Origin` header and a valid cookie. The upgrade is refused.

## References

- [RFC 6455: the WebSocket protocol](https://www.rfc-editor.org/rfc/rfc6455.html)
- [ws library API: maxPayload and bufferedAmount](https://github.com/websockets/ws/blob/master/doc/ws.md)
- [nginx WebSocket proxying](https://nginx.org/en/docs/http/websocket.html)
- [Redis pub/sub delivery semantics](https://redis.io/docs/latest/develop/pubsub/)
