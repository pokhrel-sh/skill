---
name: choose-consistency-models
description: Assign each operation the weakest consistency that keeps its invariant true, then find the exact database settings that deliver it. Use when users see stale or vanishing data, when choosing quorum or replica read settings, when someone says "we're eventually consistent" about money or inventory, or when a database promises strong consistency and tests disagree. Not for isolation between transactions on one node; see choose-transaction-isolation-levels.
license: MIT
metadata:
  subcategory: distribution
  technologies: postgresql, cassandra, dynamodb, mongodb, spanner
  stage: design
  level: senior
  environment: distributed system
  tools: database settings, jepsen reports
  outputs: invariant table, per-operation consistency setting, anomaly tests
  related: choose-transaction-isolation-levels, handle-replication-lag-in-applications, design-multi-region-active-active, design-conflict-free-replicated-data, choose-database-engine
  version: '1.0'
  provenance: original
---

# Choose consistency models

End state: a table listing each operation, the invariant it protects, the anomaly you accept, and the setting that enforces it. No system-wide label such as "CP".

## Workflow

1. **Write invariants as sentences that can be false**: "a seat has at most one holder", "a user who posted sees the post", "the total never decreases". Features without an invariant can take the cheapest reads.
2. **Match each to the weakest sufficient guarantee.**

   | The invariant is about | Needs |
   |---|---|
   | At most one, never below zero, unique name | Linearizable compare-and-set on one key, or a serializable transaction if several rows are involved |
   | One user's view of their own actions | Read-your-writes and monotonic reads, per session |
   | A reply never appearing before its question | Causal consistency |
   | Counts, feeds, search | Eventual, with a stated staleness bound you measure |

3. **Look up what the product really does by default.** Names mislead:
   - DynamoDB reads are eventually consistent unless `ConsistentRead` is true, and global secondary indexes cannot offer it at all.
   - PostgreSQL `synchronous_commit = on` waits for the standby to *flush*, not to apply, so a read on that standby can still be stale. `remote_apply` closes the gap. With `synchronous_standby_names` empty, neither waits for a standby.
   - Cassandra with R + W > N gives overlap, not linearizability; conflicting writes are settled by timestamp, so a client with a fast clock wins. Conditional updates need lightweight transactions.
   - MongoDB sessions are causally consistent only with `majority` for both read and write concern.
4. **Choose who pays.** Strong writes across regions cost at least one round trip between them; strong reads may too. If only a few operations need it, pin those records to one region instead of upgrading everything.
5. **Decide behaviour during a partition per operation**: refuse, serve stale with a label, or accept and reconcile. That is a product decision; get it from the product owner in writing.
6. **Encode the choice in the data access layer** as named methods, for example `getBalanceForDebit` and `getBalanceForDisplay`. A flag passed at each call site will be forgotten.

## Pitfalls

- **Check, then act, across two reads.** A strongly consistent read followed by an unconditional write is still a race. The condition must travel with the write.
- **Linearizable is not serializable.** The first concerns real-time order on single objects; the second concerns transactions and allows results that ignore real time. Asking for "strong" without saying which leads to the wrong product.
- **Caches undo the guarantee.** A linearizable database behind a cache with a 60-second lifetime gives 60-second staleness.
- **Session guarantees break on failover or device change**, since the session token or sticky connection is lost. Pass a version or log position with the user's requests.
- **Staleness is unbounded unless bounded.** "Usually under a second" describes a healthy day. Decide what happens at five minutes of lag, for example removing the replica from rotation.

## Verify

- For each compare-and-set invariant, run 50 concurrent clients on one key while killing the leader, then check the final history: successes must not exceed what the rule allows.
- Delay replication on purpose (`recovery_min_apply_delay` on a PostgreSQL standby) and click through the main flows.
- Read the product's Jepsen analysis, if one exists, for the version and settings you run.
- Alert on measured staleness against the bound in the table.

## References

- [Jepsen: consistency models](https://jepsen.io/consistency/models)
- [PostgreSQL synchronous_commit](https://www.postgresql.org/docs/current/runtime-config-wal.html#GUC-SYNCHRONOUS-COMMIT)
- [DynamoDB read consistency](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html)
