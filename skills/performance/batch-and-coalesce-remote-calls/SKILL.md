---
name: batch-and-coalesce-remote-calls
description: Replace many small network calls with batches, pipelining or shared in-flight requests while keeping per-item errors and latency under control. Use when a trace shows dozens of identical or sequential calls for one request, when an endpoint slows in proportion to list length, when thousands of concurrent requests ask for the same key, or when a batch API returns partial failures.
license: MIT
metadata:
  subcategory: io
  technologies: redis, dynamodb, sqs, http, go
  stage: optimize
  level: mid
  environment: backend service
  tools: distributed tracing, load generator
  outputs: batched client, partial-failure handling, call count before and after
  related: prevent-graphql-n-plus-one-and-abuse, prevent-cache-stampedes, build-latency-budget-for-request, implement-retries-with-backoff-and-jitter, tune-http-client-connection-pools
  version: '1.0'
  provenance: original
---

# Batch and coalesce remote calls

Target: the number of remote calls per request is a small constant, whatever the number of items.

## Baseline

Count before changing. From traces, take calls per request by downstream at 1, 10 and 100 items, with p95 and downstream CPU. A straight line through those points confirms the pattern. A flat one means the time goes elsewhere.

## Decisions

| Situation | Technique |
|---|---|
| All keys known up front | One bulk call (`MGET`, `WHERE id = ANY($1)`, bulk endpoint) |
| Keys emerge across independent code paths in one request | Request-scoped loader that collects keys in one tick |
| Different commands, one Redis connection | Pipelining. It saves round trips but is not atomic |
| Many callers want the same key now | Coalescing: one flight, shared result |
| High-rate writes or events | Micro-batch by size or time, whichever comes first |
| Calls depend on each other | Move the logic to the server side; batching cannot help |

## Workflow

1. **Set the batch size by sweep**, not from the maximum allowed. Try 10, 50, 100, 500. Per-item cost falls, then flattens, while p99 and failure blast radius keep rising. Take the smallest size on the flat part.
2. **Split by the server's limits.** DynamoDB `BatchGetItem` takes 100 items and 16 MB; SQS `SendMessageBatch` takes 10 messages. Send chunks with bounded parallelism.
3. **Handle partial failure per item.** These APIs return HTTP 200 with failures inside: `UnprocessedKeys` for DynamoDB, `Failed` for SQS. Retry only those entries, with backoff.
4. **Map results back by key**, not by position. Bulk endpoints often drop missing items or reorder.
5. **For time-window batching**, begin with a linger of 1 to 5 ms. Under load, batches fill before the timer; when idle, everyone pays the wait.
6. **Coalesce with a shared flight**:

   ```go
   ch := group.DoChan(key, func() (any, error) {
       ctx, cancel := context.WithTimeout(context.WithoutCancel(parent), 2*time.Second)
       defer cancel()
       return fetch(ctx, key)
   })
   select {
   case r := <-ch:
       return r.Val, r.Err
   case <-parent.Done():
       return nil, parent.Err()
   }
   ```

## Pitfalls

- **The first caller's cancellation fails everyone** if the shared flight uses its context. The snippet detaches it and lets each caller leave alone.
- **Coalescing across users** returns one tenant's data to another when the key omits identity or permissions.
- **Shared mutable results.** All waiters receive the same pointer; copy it or treat it as read-only.
- **A giant `IN` list** can switch the database plan to a scan and fills statement caches with one entry per list length. Prefer an array parameter.
- **Pipelines of unlimited length** hold every reply in server memory. Send in blocks of a few hundred to a few thousand.
- **One poison item** can fail an all-or-nothing batch forever. On error, bisect the batch to isolate it.
- **Loader caches that outlive the request** serve stale or unauthorised data.

## Verify

- Calls per request at 1, 10 and 100 items: before linear, after constant or stepped by chunk size.
- p95 at low traffic has not risen by more than the linger time.
- Make the downstream fail three of 100 items. The caller gets 97 results and three precise errors.
- 500 concurrent requests for a cold key produce one downstream call; cancelling the first caller does not disturb the other 499.
- A test asserts the query count for the endpoint, so the loop cannot return.

## References

- [DynamoDB BatchGetItem](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchGetItem.html)
- [Redis pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/)
- [Go singleflight](https://pkg.go.dev/golang.org/x/sync/singleflight)
