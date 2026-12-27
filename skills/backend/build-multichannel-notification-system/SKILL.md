---
name: build-multichannel-notification-system
description: Route one product event to in-app, push, email, SMS and chat with user preferences, quiet hours, batching and per-channel delivery state. Use when notification code is scattered across features, when users get the same alert on four channels, when a digest arrives at 3 am, or when opted-out users still receive messages. Not for push transport details; see implement-reliable-push-notifications.
license: MIT
metadata:
  subcategory: capabilities
  technologies: any
  stage: design
  level: senior
  environment: backend service
  tools: none
  outputs: event and delivery schema, preference model, routing rules, channel adapters
  related: send-transactional-email-reliably, implement-reliable-push-notifications, schedule-distributed-cron-jobs, build-reliable-background-jobs
  version: '1.0'
  provenance: original
---

# Build a multichannel notification system

End state: features emit facts such as "comment added", and one pipeline decides who hears about it, where, when and in what form, with an auditable reason for every message sent or withheld.

## Workflow

1. **Separate three records**: the *event* (what happened), the *notification* (one per user, the source of truth for the in-app inbox), and the *delivery* (one per channel attempt, with provider ID and state). Enforce uniqueness on `(event_id, user_id)` and `(notification_id, channel)`.
2. **Classify every type** in a registry: category, whether the user may turn it off, default channels, batching window, expiry, owner. Reject unregistered types in CI.
3. **Expand the audience in pages.** For large audiences enqueue jobs over ID ranges, so a crash resumes at a cursor instead of starting again.
4. **Evaluate at send time and not at enqueue time**: access to the subject, preferences, mute state, quiet hours, frequency cap, and whether it has been read already. Anything delayed by a batch window may have become wrong or forbidden.
5. **Batch by subject.** Open a window at the first event, collect until it closes, then render "Ana and 6 others commented". Set a maximum window length, or a busy thread postpones its own message forever.
6. **Escalate instead of broadcasting**: in-app now, push if unseen after a minute, email if unread after an hour. Reading on any channel cancels what is pending.
7. **Isolate channels** with separate queues and circuit breakers, so a slow SMS provider cannot delay in-app delivery.
8. **Record suppressions with a reason.** "Why didn't I get this?" is the most common support question.

## Decisions

| Category | User can disable | Quiet hours | Channels |
|---|---|---|---|
| Security and login codes | No | Ignored | The one requested, plus a warning to a second address for account changes |
| Money and legal notices | Usually not | Deferred if not urgent | Email with in-app record |
| Collaboration | Per category and per thread | Respected | In-app first, then escalate |
| Marketing | Off unless consented | Respected | Separate consent record with time and source |

## Pitfalls

- **Quiet hours need the user's zone at the target moment.** Store an IANA zone rather than an offset, and recompute after travel or a daylight saving change.
- **Everything released at 08:00 is a self-inflicted spike.** Spread the release over a window.
- **Permission leaks.** A document unshared during the batch window must not have its title appear in the digest. Lock-screen previews need a redacted form for sensitive types.
- **Dead push tokens accumulate.** Delete them on FCM `UNREGISTERED` or APNs `410`; otherwise, delivery metrics drift down and look like a product problem.
- **One emoji changes the SMS bill.** GSM-7 fits 160 characters, or 153 per part when split; a single character outside that alphabet switches to UCS-2 with 70, or 67 per part.
- **SMS is regulated.** US local numbers need 10DLC campaign registration, and `STOP` replies must take effect everywhere, including in your own preference table.
- **Retries after a channel timeout** can double-send. Use the delivery row's ID as the provider's idempotency key.
- **Counting sends as success** rewards noise. Track opt-out rate per type and retire types that cause it.

## Verify

- Emit one event twice; the inbox shows a single entry and each channel fires at most once.
- Revoke access and disable a category while a batch window is open; nothing goes out, and both suppressions are logged with reasons.
- Run quiet-hour tests in `Asia/Kolkata` and across a daylight saving transition in `America/New_York`.
- Stall one provider in staging. Other channels keep their latency.
- Load test the largest realistic audience and check that a worker restart does not repeat finished pages.

## References

- [FCM error codes and token management](https://firebase.google.com/docs/cloud-messaging/manage-tokens)
- [APNs response status codes](https://developer.apple.com/documentation/usernotifications/handling-notification-responses-from-apns)
- [IANA time zone database](https://www.iana.org/time-zones)
