---
name: implement-idempotency-keys
description: Add an Idempotency-Key header to unsafe HTTP endpoints so client retries never repeat the effect. Use when a timeout or double click creates two orders or charges, mobile clients resend POSTs, or two identical requests race past an exists check. Covers key storage, in-progress locking, payload fingerprints and crash recovery. Not for queue consumers (build-idempotent-message-consumers) or the general theory (design-idempotent-distributed-operations).
license: MIT
metadata:
  subcategory: apis
  technologies: http, postgresql, rest
  stage: implement
  level: senior
  environment: backend service
  tools: sql client, curl
  outputs: idempotency table, middleware, race and crash tests
  related: design-idempotent-distributed-operations, build-idempotent-message-consumers, integrate-payment-provider-safely, design-rest-resource-models, implement-retries-with-backoff-and-jitter
  version: '1.0'
  provenance: original
---

# Implement idempotency keys

End state: any number of retries, concurrent or hours apart, with the same key yields one effect and one consistent answer, including after a crash halfway through.

## Workflow

1. **Generate the key on the client when the user forms the intent** (screen opened, cart confirmed), not when the request is sent. A key created inside the HTTP retry wrapper covers retries but not a second tap.
2. **Create the table** with uniqueness over caller, operation and key. A key alone lets one tenant collide with, or read, another's response.

   ```sql
   CREATE TABLE idempotency_keys (
     tenant_id    bigint      NOT NULL,
     operation    text        NOT NULL,
     key          text        NOT NULL,
     fingerprint  bytea       NOT NULL,
     state        text        NOT NULL DEFAULT 'started',
     locked_until timestamptz NOT NULL,
     status_code  int,
     response     jsonb,
     created_at   timestamptz NOT NULL DEFAULT now(),
     PRIMARY KEY (tenant_id, operation, key)
   );
   ```

3. **Claim by insert**, never by select-then-insert: `INSERT ... ON CONFLICT DO NOTHING`. Zero rows inserted means someone was first; read their row.
4. **Answer the replay** using the conventions of the IETF Idempotency-Key draft:

   | Existing row | Respond |
   |---|---|
   | Finished, same fingerprint | Stored status and body |
   | Still running | 409, client retries later |
   | Different fingerprint | 422, a client bug |
   | Required key missing | 400 |

5. **Fingerprint the parsed request**, canonicalised, plus path parameters. Hashing raw bytes rejects a legitimate retry whose JSON serializer reordered members.
6. **Choose the transaction shape.**
   - *Local effects only*: claim, business write and stored response share one transaction. A crash rolls everything back and the retry starts clean.
   - *External call involved*: commit the claim first, call the provider with a key derived from yours, then commit the result. On restart, resume from `state`, and ask the provider about the outcome instead of assuming failure.
7. **Expire keys** later than the longest client retry horizon, including offline mobile queues. Publish the retention period: after it, the same key executes again.

## Pitfalls

- **Unexpected blocking.** In the single-transaction shape, a duplicate insert in PostgreSQL waits for the first transaction to finish instead of returning a conflict. That is correct, but it holds a connection. Set `lock_timeout` and map the failure to 409.
- **Storing transient failures.** Persisting a 429, a 503 or a validation error makes the key permanently poisoned. Save outcomes only once execution has begun, and decide explicitly for 500s: Stripe's v1 API replays them.
- **Lease shorter than the work.** If `locked_until` passes while the original is merely slow, a retry runs beside it. Extend the lease, or make the final commit conditional on still owning it.
- **Looking the key up on a read replica** misses a claim made milliseconds earlier.
- **Quoted versus bare values.** The draft defines the header as a structured-field string (`"8e03..."`), while many deployed clients send it unquoted. Normalise before comparing, or one intent becomes two keys.
- **Replaying a response to a caller who has lost access.** Authorise before returning the stored body.

## Verify

- Send 50 parallel requests with one key. One business row exists, and all responses are either the same success or a 409.
- Kill the process after the external call and before the result commit, then retry. The provider shows a single operation.
- Change the amount and resend the key: 422, and nothing is written.
- Reuse a key from a second tenant. It behaves as new.
- Count, in production, replays served and fingerprint mismatches. A rising mismatch rate means a client is reusing keys.

## References

- [IETF draft: the Idempotency-Key HTTP header field](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/)
- [Stripe: idempotent requests](https://docs.stripe.com/api/idempotent_requests)
- [PostgreSQL INSERT with ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html#SQL-ON-CONFLICT)
