---
name: design-saga-compensations
description: Order the steps of a cross-service process around a point of no return, and design undo actions, retries and timeouts so partial failure ends in a legitimate business state. Use when a flow spans payment, stock and shipping services, when a failed step leaves money captured without an order, when two-phase commit is proposed, or when compensations themselves fail. Not for running the workflow engine; see orchestrate-workflows-with-temporal.
license: MIT
metadata:
  subcategory: distribution
  technologies: any, kafka, temporal
  stage: design
  level: senior
  environment: distributed system
  tools: workflow engine or message broker
  outputs: step table with compensations, saga state machine, timeout policy, stuck-saga alert
  related: orchestrate-workflows-with-temporal, implement-transactional-outbox-with-kafka, design-idempotent-distributed-operations, model-state-machines-explicitly, build-idempotent-message-consumers
  version: '1.0'
  provenance: original
---

# Design saga compensations

End state: a table in which each step has an owner, an undo or a reason it needs none, and a timeout rule; and a persisted state machine in which every saga reaches a final state or raises an alert.

## Workflow

1. **Check that you need one.** If two steps can live in one service and one database, a local transaction beats any saga.
2. **Classify the steps**, then sort them:
   - *Compensatable*: can be undone (reserve stock, authorise card).
   - *Pivot*: the single go or no-go step. After it, the saga only moves forward.
   - *Retriable*: must eventually succeed (send confirmation, issue invoice).

   Put everything likely to fail before the pivot, and irreversible effects (email, parcel handover) after it.
3. **Replace commit-and-undo with reserve-and-confirm** where a provider supports it. Authorise a card and capture later rather than charge and refund: voiding is usually quicker and avoids a visible charge. Reservations need an expiry in the owning service, in case the saga dies.
4. **Fill in the table** with people who handle the exceptions today.

   | Step | Undo | If undo is impossible | Timeout means |
   |---|---|---|---|
   | Reserve stock | Release reservation | Expires after 15 min | Query by saga ID |
   | Authorise card | Void | Expires at issuer | Query by our reference |
   | **Capture (pivot)** | none | Refund is a new process | Query, then retry |
   | Create shipment | none | Manual return | Retry with the same key |

5. **Persist the intent before each call and the outcome after it.** On restart, a step marked "started" is unknown, neither done nor failed. Resolve it by asking the participant.
6. **Key every call** with saga ID plus step name, for both the action and its undo.
7. **Compensate in reverse order**, unless undos are independent. Retry them with backoff without limit, and alert a human after a set age. A compensation must not have a business reason to refuse.

## Isolation between sagas

Other requests see intermediate states, because each step commits. Choose a countermeasure per entity:

- Status field such as `PENDING` that other operations must respect (a semantic lock). Decide what they do: wait, refuse, or queue.
- Commutative updates (`stock = stock - 2`) in place of writing absolute values, so undo does not erase someone else's change.
- Re-read and compare the version immediately before the pivot.

## Pitfalls

- **Undo arriving before the action.** The action times out in the network, the saga sends the undo, then the action lands and stays forever. The participant must record an undo for an unknown key and refuse the later action.
- **Treating timeout as failure.** Compensating a payment that did succeed, then retrying the order, bills twice or ships free.
- **Undo as "restore the previous value".** It overwrites concurrent changes. Undo is a new business action, such as a credit note.
- **Choreography beyond a few steps.** With undo paths, nobody can tell where an order is stuck. Use an orchestrator.
- **Changing step order while sagas are in flight.** Store the definition version with each instance, and let old ones finish on it.

## Verify

- Crash the orchestrator before and after each call. For N steps that is 2N runs, and each must end in a final state from the table.
- Deliver the undo first, then the action: no effect remains.
- Reject at every step in turn, and compare ledgers across services at the end.
- Alert on the age of the oldest unfinished saga per state, and run a daily reconciliation between payment captures and orders.

## References

- [Saga pattern, microservices.io](https://microservices.io/patterns/data/saga.html)
- [Azure Architecture Center: Saga design pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/saga)
- [Azure Architecture Center: Compensating Transaction pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/compensating-transaction)
