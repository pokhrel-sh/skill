---
name: test-message-driven-systems
description: Test producers and consumers on Kafka, RabbitMQ or SQS, including duplicates, reordering, poison messages and crashes, without sleeps. Use when a consumer test sometimes receives nothing, passes alone but not in the suite, uses Thread.sleep to wait, or when double processing appears only in production. Not for building the deduplication itself; see build-idempotent-message-consumers.
license: MIT
metadata:
  subcategory: integration
  technologies: kafka, rabbitmq, sqs
  stage: test
  level: senior
  environment: any
  tools: testcontainers, awaitility
  outputs: handler tests, broker tests with unique topics, failure-injection cases
  related: build-idempotent-message-consumers, run-integration-tests-with-testcontainers, handle-dead-letter-queues-and-replay, test-concurrent-code-systematically, write-consumer-driven-contract-tests
  version: '1.0'
  provenance: original
---

# Test message-driven systems

End state: handler logic is tested without a broker, a small set of broker tests covers delivery semantics, and every wait ends on a condition.

## Workflow

1. **Separate the handler from the listener.** `handle(event, now) -> effects` gets the bulk of the cases. The listener keeps only deserialising, acknowledging and error routing.
2. **Give each broker test its own topic or queue and its own consumer group**, with a random suffix. Shared names mean that a leftover consumer from another test takes your message.
3. **Remove the subscribe race.** Kafka's `auto.offset.reset` defaults to `latest`, and assignment happens after the first polls, so a message produced before assignment is skipped. Set `earliest` in tests, or wait until `consumer.assignment()` is non-empty before producing.
4. **Wait on the outcome**, not on time:

   ```java
   await().atMost(Duration.ofSeconds(10))
          .untilAsserted(() -> assertThat(orders.find(id)).isPresent());
   ```

5. **Prove that something did *not* happen with a sentinel.** Send the message that must be ignored, then a valid one with the same key, and wait for the second to be processed. Same key means same partition, so the first was already handled. A "nothing after 2 seconds" check passes whenever the consumer is slow or dead.
6. **Inject the delivery failures** below.

## Failure cases

| Case | How to produce it | Expected |
|---|---|---|
| Duplicate | Publish the same event id twice; then twice in parallel | One effect |
| Crash after the effect, before the acknowledgement | Throw from a hook between database commit and offset commit, start a new consumer in the same group | Redelivered, one effect |
| Out of order | Send version 3 before version 2 | Version 2 does not overwrite |
| Poison | Bytes that fail deserialisation | Goes to the dead-letter topic and the next message is processed |
| Slow handler | Processing longer than `max.poll.interval.ms`, set low | No endless rebalance and redelivery |
| Old producer | Stored payload from the previous release | Still parsed |

Deserialisation errors arise inside `poll()`, before your handler's try/catch. In Spring Kafka, only `ErrorHandlingDeserializer` lets the error handler see them; otherwise the consumer loops on the same offset.

## Pitfalls

- **One partition in tests, twelve in production.** Ordering bugs disappear. Create topics explicitly with several partitions, rather than by auto-creation with broker defaults.
- **Transactional producers with default consumers.** `isolation.level` is `read_uncommitted`, so tests see aborted records. Match the production setting.
- **`TopologyTestDriver` processes one record at a time, synchronously.** It shows neither repartitioning races nor record caching. Add one test on a real broker for joins and suppression.
- **Asserting on the mock producer's `send` call** skips serialisation and headers. Assert on the bytes consumed from the topic.
- **SQS in emulators** may not reproduce visibility-timeout expiry or FIFO group blocking faithfully. Cover these against a real queue on a schedule.

## Verify

- Repeat the broker tests 100 times with no failure and no fixed sleep in the source.
- Disable the deduplication check. The duplicate and crash cases go red.
- Stop the consumer entirely. Every test fails, including the "is ignored" ones.

## References

- [Kafka consumer configuration](https://kafka.apache.org/documentation/#consumerconfigs)
- [Spring Kafka: testing applications](https://docs.spring.io/spring-kafka/reference/testing.html)
