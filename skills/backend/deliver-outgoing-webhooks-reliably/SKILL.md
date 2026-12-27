---
name: deliver-outgoing-webhooks-reliably
description: Send webhooks to customer endpoints with signatures, multi-day retries, tenant isolation and SSRF protection. Use when building a webhook product, when one slow customer endpoint delays everyone, when consumers ask for retries, replay or signature verification, or when user-supplied URLs reach internal services. Not for consuming webhooks; see receive-and-verify-webhooks.
license: MIT
metadata:
  subcategory: capabilities
  technologies: http, any
  stage: implement
  level: senior
  environment: backend service
  tools: curl, queue
  outputs: delivery pipeline, signing scheme, endpoint health policy, customer delivery log
  related: receive-and-verify-webhooks, implement-transactional-outbox-with-kafka, prevent-ssrf, implement-retries-with-backoff-and-jitter, implement-circuit-breakers
  version: '1.0'
  provenance: original
---

# Deliver outgoing webhooks reliably

End state: events reach healthy endpoints in seconds, a broken endpoint affects only its owner, and customers can see, verify and replay what was sent.

## Workflow

1. **Record the event with the business change**, through an outbox, then fan out one delivery row per subscribed endpoint. Fix the serialised body at this moment. Every attempt sends the same bytes.
2. **Adopt the Standard Webhooks headers** and avoid inventing a scheme. Consumers can then use existing libraries:

   ```text
   webhook-id: msg_2KWPBgLl            (same on every retry; the consumer's dedup key)
   webhook-timestamp: 1674087231       (time of this attempt)
   webhook-signature: v1,BASE64_HMAC v1,BASE64_HMAC_OLD_KEY
   ```

   Sign `id.timestamp.body` with HMAC-SHA256, again for each attempt because the timestamp changes. During rotation send both signatures, separated by a space.
3. **Isolate endpoints.** Cap in-flight requests per endpoint at a handful, and move an endpoint that times out repeatedly to a slow lane. With one shared worker pool, a single hanging receiver with a 30 s timeout consumes every worker.
4. **Retry over days**: for example 5 s, 5 min, 30 min, 2 h, 5 h, 10 h, then daily to about three days, with jitter. Honour `Retry-After`.
5. **Give up visibly.** After sustained failure, disable the endpoint and email its owner. A `410 Gone` disables it immediately.
6. **Offer self-service**: attempt history with status, latency and the first kilobyte of the response, manual resend, and replay by time range.

## Decisions

| Question | Choose |
|---|---|
| Full or thin payload? | Thin (type and ID) when data is sensitive or changes quickly; full when consumers cannot call back. Say which in the docs, as changing later breaks people |
| HMAC or asymmetric? | HMAC by default. Ed25519 when consumers must not be able to forge, or keys live in an HSM |
| Ordering? | Do not promise it. Include a per-object version so consumers can drop stale events |

## SSRF controls

The destination is attacker-controlled input. Resolve the name, reject private, loopback, link-local and metadata ranges for IPv4 and IPv6, and connect to *the address you checked*; a second lookup allows DNS rebinding. Do not follow redirects. Send through an egress proxy in a subnet that has no route to internal services. Re-check on every attempt and not only at registration.

## Pitfalls

- **Unbounded response reading.** An endpoint can stream forever. Cap the bytes read and the *total* time as well as the connect time.
- **Echoing the response body to the customer** turns an SSRF hole into a readable one. Truncate it, and show it only after the address checks have passed.
- **Re-serialising before signing** yields a body that differs from the signature by a space. Sign the bytes you transmit.
- **3xx counted as success.** Only 2xx is.
- **Retrying a 4xx just once.** Many receivers return 401 or 404 during their own bad deploy; use the full schedule for everything except 410.
- **Deploys that lose the in-memory schedule.** Keep `next_attempt_at` in the database.
- **Stable egress addresses** become a contract once customers allowlist them. Publish the list before the first large customer asks.

## Verify

- Point one endpoint at a server that accepts and never answers. Other tenants' delivery latency does not move.
- Register names resolving to `127.0.0.1`, `169.254.169.254` and `::ffff:10.0.0.1`, and one whose answer changes between lookups; all are refused.
- Verify a delivery with an independent Standard Webhooks library, before and during key rotation.
- Fail an endpoint for a day, recover it, and confirm that the backlog drains at the per-endpoint cap instead of flooding it.

## References

- [Standard Webhooks specification](https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md)
- [OWASP API7:2023 Server Side Request Forgery](https://owasp.org/API-Security/editions/2023/en/0xa7-server-side-request-forgery/)
- [Smokescreen egress proxy](https://github.com/stripe/smokescreen)
