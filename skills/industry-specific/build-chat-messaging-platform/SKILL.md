---
name: build-chat-messaging-platform
description: Build one-to-one and group messaging with ordered delivery, multi-device sync, read state, push notifications and offline recovery. Use when messages arrive out of order or twice, unread badges disagree between phone and web, reconnecting clients miss messages, or large groups overload the servers. Not for connection infrastructure alone; see scale-websocket-servers.
license: MIT
metadata:
  subcategory: platforms
  technologies: websocket, sql, redis
  stage: design
  level: senior
  environment: messaging backend
  tools: network link conditioner, load generator
  outputs: message log schema, sync protocol, receipt model, push policy
  related: scale-websocket-servers, build-multichannel-notification-system, implement-idempotency-keys, implement-cursor-pagination, build-content-moderation-pipeline
  version: '1.0'
  provenance: original
---

# Build a chat messaging platform

End state: the conversation log on the server is the truth, any device can catch up from its last known position, and losing a socket never loses a message.

## Workflow

1. **Give each conversation an append-only log with its own sequence number.** Assign it on the server in the transaction that inserts the message. Clocks, whether of client or server, are for display and never for order.
2. **Send with a client-generated ID** and a unique constraint on sender and that ID. The device shows the message at once, retries until acknowledged, and replaces the temporary entry when the acknowledgement carries the sequence.
3. **Acknowledge after the durable write**, not after broadcast.
4. **Make the socket a hint.** A push over the connection says "conversation C is now at 142". If the client has 140, it fetches 141 to 142. That one rule solves gaps, reconnects and lost broadcasts.
5. **Sync on connect:** the client sends its last sequence for each conversation, or one per-user cursor over an inbox log. Use the latter once people have hundreds of conversations.
6. **Store read state as a watermark:** `last_read_seq` per member, only ever increased. Unread equals the latest sequence minus that, less own messages. A row for each message and reader explodes in groups.
7. **Push to phones** only when no device is actively showing the conversation. Collapse by conversation, and let opening the app trigger a sync, because pushes are not guaranteed.

## Decisions

| Group size | Delivery |
|---|---|
| Up to a few hundred | Publish to each online member's connection |
| Thousands | Publish once per server node subscribed to the conversation |
| Very large channels | Send a "changed" signal, clients fetch; drop typing indicators and individual receipts |

- **Edits and deletions:** append as events with their own sequence referring to the original. Overwriting a row leaves offline devices unaware.
- **End-to-end encryption:** decide at the start, since it removes server search, content moderation and simple web access. Use an existing protocol such as MLS (RFC 9420) or the Signal protocol, with specialist review. Never design your own.
- **History for new members:** define visibility from the joining sequence.

## Pitfalls

- Using `max(seq) + 1` without a lock gives duplicates under concurrency. Increment a counter on the conversation row; it serialises only that conversation.
- Sequence gaps after rolled-back sends make clients wait forever for a missing number. Allocate in the same transaction as the insert, or let the fetch reply confirm the range.
- Presence is costlier than messages: each status change goes to all contacts. Send it only for people currently visible on screen, and expire by heartbeat.
- Removing a member must stop their live subscription, not only later fetches.
- Push notifications show message text on lock screens and pass through Apple or Google. Offer a setting without content.
- Attachments: upload first, send the message with a reference afterwards, and scan before others can download.
- Blocks, reports and rate limits for first contact belong in the first release. Spam appears in the first week.

## Verify

- Two devices, one in flight mode for an hour with 300 messages arriving and 5 being sent. Both converge to an identical log.
- Drop 20% of socket frames; no message is missing after the next sync.
- Send the same client ID ten times in parallel, one row exists.
- Read on the web and watch the phone badge clear.
- Ramp up to the largest planned group with everyone online, and measure 99th percentile time from send to display.

## References

- [RFC 9420, Messaging Layer Security](https://www.rfc-editor.org/rfc/rfc9420.html)
- [Apple, generating a remote notification](https://developer.apple.com/documentation/usernotifications/generating-a-remote-notification)
