---
name: receive-and-verify-webhooks
description: Accept third-party webhooks safely by verifying signatures over raw bytes, storing first, and processing asynchronously in any order. Use when signature checks fail although the secret is right, when a provider disables the endpoint for timeouts, when events are processed twice, or when adding Stripe, GitHub or Slack callbacks. Not for sending them; see deliver-outgoing-webhooks-reliably.
license: MIT
metadata:
  subcategory: capabilities
  technologies: http, python, nodejs
  stage: implement
  level: mid
  environment: backend service
  tools: curl, provider cli
  outputs: webhook endpoint, event table, async processor, replay test
  related: deliver-outgoing-webhooks-reliably, build-idempotent-message-consumers, integrate-payment-provider-safely, handle-dead-letter-queues-and-replay
  version: '1.0'
  provenance: original
---

# Receive and verify webhooks

End state: forged and stale requests are rejected, genuine ones are stored and acknowledged within a second, and duplicates or reordering change nothing.

## Workflow

1. **Capture the raw body before any parser runs.** Parsing and re-serialising JSON changes whitespace or key order, and the signature no longer matches. This is the usual reason for "the secret is right but verification fails".

   | Framework | Raw bytes |
   |---|---|
   | Express | `express.raw({ type: 'application/json' })` on the route, registered *before* a global `express.json()` |
   | NestJS | `NestFactory.create(AppModule, { rawBody: true })`, then `req.rawBody` |
   | FastAPI | `await request.body()`, with no body model on the route |
   | Rails | `request.raw_post` |

2. **Use the provider's library if it has one.** For Standard Webhooks senders, the check is:

   ```python
   import base64, hashlib, hmac, time

   def verify(raw_body: bytes, headers, secrets, tolerance=300):
       msg_id, ts = headers["webhook-id"], headers["webhook-timestamp"]
       if abs(time.time() - int(ts)) > tolerance:
           raise ValueError("stale timestamp")
       signed = f"{msg_id}.{ts}.".encode() + raw_body
       sent = [s.partition(",")[2] for s in headers["webhook-signature"].split() if s.startswith("v1,")]
       for secret in secrets:
           key = base64.b64decode(secret.removeprefix("whsec_"))
           want = base64.b64encode(hmac.new(key, signed, hashlib.sha256).digest()).decode()
           if any(hmac.compare_digest(want, s) for s in sent):
               return msg_id
       raise ValueError("no matching signature")
   ```

   `secrets` is a list so that old and new keys both work during rotation.
3. **Insert the raw event** with a unique constraint on `(provider, event_id)`, and answer 2xx. On conflict, answer 2xx as well.
4. **Process from the table or a queue**, with retries of your own. Provider retries are your safety net for *receiving* and should not be the engine for processing.
5. **Treat the event as a hint.** Fetch the object from the provider's API when order matters, since `updated` can arrive before `created`.
6. **Backfill gaps.** After an outage, list events or objects from the provider's API for that period, because retries stop after a few days.

## Decisions: which status to return

| Situation | Status |
|---|---|
| Stored, duplicate, or a type you ignore | 2xx |
| Bad signature or stale timestamp | 400 or 401, and nothing stored beyond a counter |
| Could not store the event | 5xx, so that the provider retries |
| Your business logic failed | Still 2xx; the event is safe in your table |

## Pitfalls

- **Short deduplication windows.** The Standard Webhooks text suggests five minutes as an example, but Stripe retries for up to three days. Keep IDs longer than the sender's full schedule.
- **A retry carries a fresh timestamp in some schemes and the original in others.** If late retries fail your tolerance check, read the provider's rule before widening it.
- **Setting tolerance to 0 in Stripe's libraries disables the recency check** instead of making it strict.
- **CSRF middleware and login redirects** answer 403 or 302 before your code runs. Exempt the route.
- **Secrets differ per endpoint and per mode.** The one printed by `stripe listen` never matches a dashboard endpoint.
- **Clock drift** on the host rejects everything at once. Check NTP before debugging cryptography.
- **IP allowlists are an addition** to signatures and not a substitute.

## Verify

- Replay a captured request with one byte changed, with a timestamp ten minutes old, and with the signature header removed. Each is refused.
- Send the same event 20 times concurrently: one row, one effect.
- Stop the worker, send events and restart it; everything is processed and the provider saw only 2xx.
- Measure response time at the 99th percentile under a burst such as a bulk import, and compare it with the provider's timeout.

## References

- [Stripe webhook signatures and retries](https://docs.stripe.com/webhooks)
- [Standard Webhooks specification](https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md)
- [GitHub: validating webhook deliveries](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries)
