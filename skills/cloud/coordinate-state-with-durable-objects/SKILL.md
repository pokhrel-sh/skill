---
name: coordinate-state-with-durable-objects
description: Use Cloudflare Durable Objects for per-entity state, coordination, WebSocket rooms and alarms. Use when Workers race on KV or D1 updates, when building chat, multiplayer, counters, seat booking or per-user rate limits at the edge, or on "Durable Object is overloaded" and lost in-memory state after a deploy or hibernation.
license: MIT
metadata:
  subcategory: cloudflare
  technologies: cloudflare durable objects, cloudflare workers, sqlite, websocket
  stage: implement
  level: senior
  environment: cloudflare
  tools: wrangler, vitest
  outputs: durable object class, sharding key, wrangler configuration
  related: build-cloudflare-workers, scale-websocket-servers, build-collaborative-editing-backend, implement-distributed-rate-limiting
  version: '1.0'
  provenance: original
---

# Coordinate state with Durable Objects

End state: one object per unit of coordination, all durable facts in its SQLite storage, and idle connections that cost no compute.

## Workflow

1. **Choose the key from what must be serialised**: a room, a document, an event's seat map, a user. One object is single-threaded, with a soft limit near 1,000 requests per second. A single "global" object is the most common design error.
2. **Declare the class** with SQLite storage. Recent Wrangler configuration uses `exports`; older projects use a `migrations` list. A Worker can use only one of the two, so follow what the repository already has.

   ```toml
   [[durable_objects.bindings]]
   name = "ROOMS"
   class_name = "ChatRoom"

   [exports.ChatRoom]
   type = "durable-object"
   storage = "sqlite"
   ```

3. **Create tables in the constructor** inside `ctx.blockConcurrencyWhile()`, so no request sees a half-built schema. Do not use that call around external requests; it stops the whole object.
4. **Write storage first, then memory, then broadcast.** Memory is a cache that vanishes on eviction, deployment and hibernation.
5. **Accept sockets with `ctx.acceptWebSocket(server)`**, not `server.accept()`, so the object can hibernate while clients stay connected. Save per-connection facts with `serializeAttachment` (16,384 bytes at most) and restore them in the constructor through `ctx.getWebSockets()`.
6. **Use the alarm as a scheduler.** An object has one alarm. Keep a table of due times, set the alarm to the earliest, and set the next one in `alarm()`. Delivery is at least once, with up to 6 retries, so make the handler idempotent.

## Pitfalls

- **`await fetch()` lets other requests in.** Storage operations hold back new events; external I/O does not. A check made before a fetch may be false after it. Re-check, or reserve in storage first and confirm afterwards.
- **`setTimeout` and `setInterval` prevent hibernation**, so a heartbeat timer bills every idle room. Use `setWebSocketAutoResponse` for ping and pong, which does not wake the object.
- **A stub that has thrown may stay broken.** Create a new stub before retrying. Retry when `error.retryable` is true, and never when `error.overloaded` is true.
- **Location is fixed by the first `get()`.** Creating objects from a script in one region places them all there. Create on real traffic or pass `locationHint`; later hints are ignored.
- **Every deploy disconnects WebSockets.** Clients need reconnection with jitter and a resume cursor.
- **Deleting a class deletes its data** permanently, without a trash. Renaming needs the documented tombstone, not a new name in code.
- **At 10 GB per object, writes fail with `SQLITE_FULL`** while reads continue. Prune or split before that.

## Verify

- Send 100 concurrent bookings for one seat. Exactly one succeeds.
- Leave a room idle until it hibernates, then send a message. State and attachments are intact, and duration charges stayed flat while idle.
- Throw inside `alarm()` once and confirm that the retry causes no second effect.
- Compare requests per object ID. If one takes most of the traffic, the key is too coarse.

## Rollback

SQLite-backed objects support point-in-time recovery for the last 30 days, per object. Record a bookmark with `ctx.storage.getCurrentBookmark()` before a risky data migration.

## References

- [Rules of Durable Objects](https://developers.cloudflare.com/durable-objects/best-practices/rules-of-durable-objects/)
- [WebSocket hibernation](https://developers.cloudflare.com/durable-objects/best-practices/websockets/)
- [Durable Objects limits](https://developers.cloudflare.com/durable-objects/platform/limits/)
- [Error handling](https://developers.cloudflare.com/durable-objects/best-practices/error-handling/)
