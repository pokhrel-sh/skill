---
name: design-idempotent-distributed-operations
description: Make an operation safe to repeat across every hop of client, queue, worker and third party by choosing identity, scope and memory for deduplication. Use when retries create duplicates, when a "exactly once" claim needs checking end to end, when a dead-letter replay repeated old effects, or when a dedupe window is shorter than the retry horizon. Not for the HTTP header mechanics; see implement-idempotency-keys.
license: MIT
metadata:
  subcategory: distribution
  technologies: any, postgresql, sqs, kafka
  stage: design
  level: senior
  environment: distributed system
  tools: sql client
  outputs: operation identity scheme, dedupe retention, per-hop guarantee table, duplicate tests
  related: implement-idempotency-keys, build-idempotent-message-consumers, implement-retries-with-backoff-and-jitter, achieve-exactly-once-stream-processing, handle-dead-letter-queues-and-replay
  version: '1.0'
  provenance: original
---

# Design idempotent distributed operations

End state: one identity follows an intent through every hop, each hop states how it recognises a repeat and for how long, and the memory outlives the longest possible retry.

## Workflow

1. **Draw the chain and mark who retries.** Include the human pressing the button again, the SDK's built-in retries, the broker's redelivery, and an operator replaying last month's dead letters. The longest of these is the *retry horizon*.
2. **Prefer operations that are naturally repeatable.**

   | Instead of | Use |
   |---|---|
   | Add 10 to balance | Insert ledger entry with a unique operation ID, and derive the balance |
   | Create order | Put order with an ID chosen by the client |
   | Set status to shipped | Transition from packed to shipped, conditional on the current state |
   | Append to file | Write a file named after the input's hash |

3. **Create the identity where the intent arises.** The client generates it once per user action and persists it before the first attempt. A key generated inside the retry loop, or by the gateway, differs per attempt and deduplicates nothing.
4. **Derive child identities deterministically**: parent ID plus step name (`op_81/charge`). A worker that repeats a step after a crash then produces the same key for the payment provider.
5. **Record the key in the same transaction as the effect.**

   ```sql
   WITH claimed AS (
     INSERT INTO processed_ops (op_id) VALUES ($1)
     ON CONFLICT DO NOTHING RETURNING op_id
   )
   INSERT INTO ledger (op_id, account_id, amount_minor)
   SELECT op_id, $2, $3 FROM claimed;
   ```

   Zero rows inserted means a repeat, so return the original result. A concurrent duplicate blocks on the unique index until the first commits, which is what you want.
6. **For effects outside your database**, no transaction covers both. Record the intent, call with the derived key, record the result. If the provider has no key support, search by your reference before retrying, and accept a documented residual risk.
7. **Set retention above the retry horizon**, and reject requests older than it, by a timestamp in the message. Old replays then fail loudly.

## What platforms really cover

| Mechanism | Limit |
|---|---|
| Kafka idempotent producer | Duplicates from the producer's own retries within one session. Not an application that sends twice |
| Kafka transactions | Consume, process, produce within Kafka. Not your database or an email |
| SQS FIFO deduplication | A five-minute window |
| Stripe idempotency keys | Pruned after at least 24 hours in API v1 |

## Pitfalls

- **Checking first, inserting later** in two statements: two workers both pass the check.
- **Hash of the payload as identity.** Two genuine purchases of the same coffee become one, and a retry with a fresh timestamp becomes two.
- **Marking done before acting.** A crash in between loses the operation permanently, and it looks like a successful duplicate.
- **Same key, different content.** Store a fingerprint of the request and refuse a mismatch.
- **Deduplicating failures.** Remember permanent outcomes. Transient errors must remain retryable.
- **Downstream repeats after an upstream dedupe.** The first attempt may have crashed after the write but before publishing the event. Repeats must re-check that later steps happened.

## Verify

- Send every message in a staging queue twice, and once more in random order a day later. Compare table checksums with a clean run.
- Fire 50 parallel requests with one identity: one effect, 50 consistent responses.
- Kill the worker between each pair of steps, and count external calls by derived key.
- Replay one dead letter older than the retention. It must be refused, not executed.

## References

- [Making retries safe with idempotent APIs, Amazon Builders' Library](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)
- [Stripe API: idempotent requests](https://docs.stripe.com/api/idempotent_requests)
- [Kafka documentation: message delivery semantics](https://kafka.apache.org/documentation/#semantics)
- [SQS FIFO exactly-once processing](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/FIFO-queues-exactly-once-processing.html)
