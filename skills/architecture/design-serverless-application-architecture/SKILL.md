---
name: design-serverless-application-architecture
description: Design functions, queues and managed workflows so concurrency, retries, timeouts and downstream limits line up. Use when building on AWS Lambda or a similar platform, when a function fleet exhausts database connections, when API calls end in 504 or 429 under load, when duplicate invocations cause double effects, or when comparing cost with containers. Not for tuning cold starts of a single function; see tune-aws-lambda-cold-starts-and-concurrency.
license: MIT
metadata:
  subcategory: styles
  technologies: aws-lambda, sqs, step-functions, dynamodb, api-gateway
  stage: design
  level: senior
  environment: aws
  tools: aws cli, infrastructure as code
  outputs: concurrency budget, timeout chain, failure destinations, cost comparison
  related: tune-aws-lambda-cold-starts-and-concurrency, model-capacity-with-queueing-theory, design-idempotent-distributed-operations, orchestrate-workflows-with-temporal, choose-message-broker
  version: '1.0'
  provenance: original
---

# Design a serverless application architecture

End state: a written budget showing that peak concurrency fits every downstream limit, each asynchronous path has a retry count and a destination for failures, and nobody waits on work that outlives the request timeout.

Quotas change often. The values here come from AWS documentation as of late 2026; read the account's own through Service Quotas, since new accounts start lower.

## Workflow

1. **Budget concurrency first.** Concurrent executions = requests per second x average duration in seconds. 800 rps at 250 ms needs 200. The regional default is 1,000 shared by every function in the account, so a batch job can throttle the checkout API. Give critical functions reserved concurrency and put noisy ones in another account.
2. **Check each downstream against that number.** One execution environment holds its own database connection. 1,000 environments against a database allowing 400 fails, so choose one: a connection proxy, an HTTP-based data API, a store without connections, or a queue with bounded consumers.
3. **Bound queue consumers with the event source mapping's `MaximumConcurrency`** (2 to 1,000). Using reserved concurrency alone lets pollers fetch messages the function then throttles; each throttled receive counts against `maxReceiveCount`, and healthy messages land in the dead-letter queue.
4. **Order the timeouts.** Downstream call < function timeout < caller timeout. For SQS, set visibility timeout to at least six times the function timeout plus the batching window, and `maxReceiveCount` to 5 or more.
5. **Return early on slow work.** API Gateway REST integrations default to 29 seconds. Regional APIs can be raised in exchange for throttle quota, but accepting the job, returning 202 and letting the client poll survives client disconnects as well.
6. **Pick the orchestrator.**

   | Need | Use |
   |---|---|
   | Service integrations, waits up to a year, visual audit | Step Functions Standard, within 25,000 history events per execution |
   | High volume under 5 minutes, steps safe to repeat | Express workflow |
   | Logic best written as code in one function | Lambda durable functions, with deterministic code outside steps |

   Workflow state is limited to 256 KiB, so pass object keys, not documents.
7. **Compare cost at the steady load.** Multiply requests by duration and memory, then add gateway, logging, state transitions and NAT. Constant high utilisation favours containers; long idle gaps favour functions.

## Pitfalls

- **Every asynchronous trigger can deliver twice.** Deduplicate by business key inside the function.
- **One bad record fails the whole batch** unless `ReportBatchItemFailures` is enabled and the handler returns the failed IDs. An unhandled exception still returns everything.
- **Function calling function synchronously** pays for both while one waits, and stacks two timeouts. Use a queue, a workflow, or a library.
- **An object-created trigger that writes to its own prefix** loops. Separate input and output buckets.
- **Work after the response** is frozen with the environment and may resume minutes later or never. Flush telemetry and await promises before returning.
- **Raising function timeout above the queue's visibility timeout** is not rejected by Lambda, and messages are then processed in parallel with themselves.

## Verify

- Load test at twice the expected spike and watch `Throttles`, `ConcurrentExecutions` and database connections together.
- Send one poison message in a batch of ten: nine succeed once, one arrives in the dead-letter queue.
- Invoke each handler twice with the same event and compare stored state.
- Disable the database for five minutes. Queues grow, then drain without loss.

## References

- [Lambda quotas](https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html)
- [Configuring SQS event source mappings](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-configure.html)
- [Step Functions quotas](https://docs.aws.amazon.com/step-functions/latest/dg/service-quotas.html)
- [Lambda durable functions](https://docs.aws.amazon.com/lambda/latest/dg/durable-functions.html)
