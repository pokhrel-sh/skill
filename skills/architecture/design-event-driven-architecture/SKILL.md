---
name: design-event-driven-architecture
description: Decide which interactions become events, what each event carries, who owns it and how the flow stays observable. Use when services call each other in long chains, when one more consumer means editing the producer, when nobody can say what happens after an order is placed, or when events carry only an ID and cause callback storms. Not for picking the broker itself; see choose-message-broker.
license: MIT
metadata:
  subcategory: styles
  technologies: kafka, rabbitmq, sns-sqs, eventbridge
  stage: design
  level: senior
  environment: distributed system
  tools: schema registry, tracing
  outputs: event catalogue, interaction decisions, event schemas, flow monitoring
  related: choose-message-broker, define-data-contracts-between-teams, design-saga-compensations, build-idempotent-message-consumers, implement-transactional-outbox-with-kafka
  version: '1.0'
  provenance: original
---

# Design an event-driven architecture

End state: every event has one owner, a stated content style and known consumers; commands and queries that need an answer stay synchronous; and any business flow can be traced across services.

## Decisions

**Event or call?** Ask what the sender does if the receiver is down.

- It must fail or change its answer: use a synchronous call.
- It carries on and the work happens later: publish an event.
- It expects one particular service to do something: that is a command. Send it to a queue owned by the receiver, and name it in the imperative. A command disguised as an event ("InvoiceRequested" with one mandatory listener) hides the dependency.

**What does it carry?**

| Style | Choose when | Watch |
|---|---|---|
| Notification (ID and type) | Payload is sensitive or large, few consumers | Each consumer calls back, so one event becomes N reads, and the callback returns the current state rather than the state at that moment |
| State transfer (full snapshot plus version) | Consumers keep their own copy, or must survive producer downtime | Schema becomes a public contract; copies need deletion handling |
| Delta | Volume makes snapshots impractical | A missed or reordered delta corrupts the copy for good |

Default to snapshot with a version for entities under a few tens of kilobytes. Consumers can then ignore order and duplicates by comparing versions.

**Choreography or orchestration?** Up to about three reacting steps with no undo: choreography. With branching, timeouts or compensation, use an orchestrator, because no single place otherwise holds the state of the flow.

## Workflow

1. **List the business moments** with domain experts, in past tense, and mark which service decides each. That service is the only publisher.
2. **Set the ordering key** to the entity whose history must be ordered. Total order across entities is rarely needed and caps throughput at one partition.
3. **Fix an envelope** for all events: event ID, type, schema version, occurred-at, producer, correlation ID, causation ID (the ID of the message that led to this one). Causation is what lets you draw the tree later.
4. **Set schema compatibility rules** in a registry, and require a deprecation window for removals.
5. **Give new consumers a way to start.** Topic history is limited by retention, so provide compacted topics or a snapshot endpoint. Without one, every new consumer begins with an ad hoc export from the producer's database.
6. **Assign failure ownership**: the consumer owns its dead letters, retries and replay; the producer owns late and malformed events.
7. **Watch the flow, not only the queues**: for each process, alert on "started and not finished within its limit". Per-queue dashboards all look healthy when an event was never published.

## Pitfalls

- **Event loops.** A updates on B's event, B on A's. Publish only when state really changed, and drop messages whose correlation ID you already produced for that entity.
- **Publishing inside the transaction, or right after it**, without an outbox. Loss is rare enough to escape tests and common enough to corrupt copies.
- **A shared "platform events" library** holding everyone's classes forces lockstep upgrades. Generate types from schemas instead.
- **Fan-out onto a synchronous dependency.** Ten consumers reacting to one bulk import can take down the service they all query. Rate-limit consumers.
- **Choreography that nobody can recite.** If the catalogue does not answer "who listens to OrderPlaced", the producer cannot change it safely.

## Verify

- Stop one consumer for an hour. The producer's latency and error rate stay flat, and the consumer catches up without manual steps.
- Pick a production correlation ID and reconstruct the whole flow from telemetry alone.
- Add a throwaway consumer in staging without touching any other repository.

## References

- [What do you mean by "event-driven"?, Martin Fowler](https://martinfowler.com/articles/201701-event-driven.html)
- [Confluent: schema evolution and compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html)
- [CloudEvents specification](https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md)
