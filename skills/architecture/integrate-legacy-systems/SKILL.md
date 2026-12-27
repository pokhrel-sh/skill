---
name: integrate-legacy-systems
description: Connect modern services to mainframes, ERPs, file drops, SOAP endpoints or untouchable databases without overloading them or losing records. Use when the only interface is a nightly file or a database nobody may change, when integration fails during batch windows, when names arrive garbled or amounts are off by 100, or when records are missing with no error. Not for keeping the foreign model out of your code; see design-anti-corruption-layer.
license: MIT
metadata:
  subcategory: boundaries
  technologies: soap, sftp, mq, cobol, sap, cdc
  stage: implement
  level: senior
  environment: enterprise backend
  tools: sql client, iconv, message broker
  outputs: integration mode choice, capacity limits, reconciliation job, outage behaviour
  related: design-anti-corruption-layer, capture-database-changes-with-debezium, migrate-with-strangler-fig, characterize-legacy-code-before-change, implement-circuit-breakers
  version: '1.0'
  provenance: original
---

# Integrate legacy systems

End state: the old system sees no more load than it was promised, your side works through its outages, and a daily reconciliation proves that no record was lost.

## Discover

- **Calendar**: batch windows, month-end freeze, maintenance, and time zone, including what it does on the two daylight-saving nights.
- **Capacity**: concurrent sessions or licences, and who else uses them. A licence limit of 20 sessions is a hard concurrency cap.
- **Hidden behaviour in triggers and stored procedures.** Writing to tables directly skips the validation that the screens perform.
- **The person who runs it.** Note what they do manually when a job fails. That is part of the interface.

## Decisions

| Available access | Prefer | Avoid |
|---|---|---|
| Supported API or queue | That, even if clumsy. It keeps vendor support | Bypassing it for speed |
| Read access to the database, log-based capture allowed | Change capture into your own store | Polling heavy queries against its primary |
| Read access only | Poll an indexed modified-at column with an overlap window | Trusting that column before checking that batch jobs update it |
| Files only | Files with manifest and counts | Treating file arrival as completeness |
| Screens only | Automation behind a queue, one session at a time | Presenting it to callers as a synchronous API |

## Workflow

1. **Put a queue in front of every write** and a local copy behind every read, so the user's request never depends on the old system being up. Label the copied data with its age.
2. **Cap concurrency below the agreed limit** in one place, shared by all of your instances. A per-instance pool multiplied by autoscaling is the usual way the ERP goes down.
3. **Make writes safe to repeat with a business reference.** Old interfaces seldom accept an idempotency key. After a timeout, search for your reference before sending again.
4. **Handle files defensively.** The sender should write to a temporary name and rename, since rename is atomic within one filesystem. Verify record count and control totals from the trailer before loading, load to staging, then switch in one transaction. Remember each file's hash, because reruns resend.
5. **Decode explicitly.** Convert with a named code page, for example `iconv -f IBM037 -t UTF-8`, but split fixed-width records on *bytes before* converting: packed-decimal fields are binary and conversion destroys them. Copybook decimals are implied, so `PIC 9(7)V99` stores 1234 for 12.34.
6. **Reconcile daily**: compare counts and sums per business date and status across both sides, store the differences, and give them an owner. Silent partial loads are the normal failure.
7. **Write down the exit**: which capability moves off first, and what must be true.

## Pitfalls

- **Modified-at polling misses rows** committed after the poll with an earlier timestamp. Re-read an overlap longer than the longest transaction and deduplicate.
- **Hard deletes are invisible** to polling. Compare key sets periodically.
- **HTTP 200 with a fault inside**, or a return code in a field, counts as success to generic clients and retries.
- **A test environment with different settings.** Compare configuration and version, not only the address, before relying on results.
- **"Real-time" façades** over nightly data. Show the as-of date to users, or they will report correct data as a bug.

## Verify

- Block the connection for a full batch window. Users keep working and the queue drains afterwards within the concurrency cap.
- Deliver a truncated file, a duplicated file and an empty file. The first is rejected, the second ignored, the third raises an alert.
- Round-trip a name with accents, a negative amount and the largest allowed amount.
- Watch the old system's own load figures for a week with its operator before removing the throttle's safety margin.

## References

- [Patterns of legacy displacement](https://martinfowler.com/articles/patterns-legacy-displacement/)
- [Debezium architecture](https://debezium.io/documentation/reference/stable/architecture.html)
- [iconv manual page](https://man7.org/linux/man-pages/man1/iconv.1.html)
