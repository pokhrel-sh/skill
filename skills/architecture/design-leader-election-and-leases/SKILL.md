---
name: design-leader-election-and-leases
description: Run exactly one active scheduler, relay or controller among replicas using leases, with bounded failover and safety when an old leader wakes up. Use when two instances run the same job, when failover takes too long, when a paused pod keeps writing after losing leadership, or when choosing between Kubernetes Leases, etcd and a database row. Not for short critical sections around a shared resource; see design-distributed-locks-with-fencing.
license: MIT
metadata:
  subcategory: distribution
  technologies: kubernetes, etcd, postgresql, go
  stage: design
  level: senior
  environment: distributed system
  tools: kubectl, etcdctl
  outputs: lease parameters, leader loop, epoch check on writes, failover test
  related: design-distributed-locks-with-fencing, schedule-distributed-cron-jobs, write-kubernetes-operators, coordinate-graceful-shutdown, design-high-availability-topology
  version: '1.0'
  provenance: original
---

# Design leader election and leases

End state: at any moment at most one instance's work takes effect, takeover happens within a known time, and a leader that lost its lease stops by itself.

## Decisions

Ask first whether one leader is needed. Partitioning work by key, or claiming rows with `FOR UPDATE SKIP LOCKED`, uses all replicas and has no failover gap. Elect a leader when work is truly global: a planner, an ordered relay, a cluster controller.

| Already running | Use |
|---|---|
| Kubernetes | A `Lease` object through client-go |
| One PostgreSQL database that the work depends on anyway | A lease row with an epoch and expiry compared with the database's `now()` |
| etcd, Consul or ZooKeeper | Its session or lease primitive |
| None of these | The database row. Do not introduce a consensus cluster for one cron job |

Avoid writing an election protocol. The storage must offer linearizable compare-and-set.

## Workflow

1. **Give each process start a unique identity**, such as pod name plus a random suffix. A restarted pod with a stable name otherwise resumes its own old lease without the epoch changing.
2. **Set three times** so that lease duration > renew deadline > retry period. Kubernetes core components use 15 s, 10 s and 2 s. After a crash, followers wait up to about the lease duration plus one retry, so roughly 17 s with those values. Shorter leases mean false failovers during API server or garbage collection pauses.
3. **Make the leader stop before the lease can expire.** It must abandon work once the renew deadline passes, measured with a monotonic clock. The follower waits for the full duration; the difference is the safety margin.
4. **Attach an epoch to every effect.** The epoch rises with each change of leader, and the target refuses older ones:

   ```sql
   UPDATE shard_state
      SET plan = $1, epoch = $2
    WHERE id = $3 AND epoch <= $2;
   ```

   Zero rows updated means "I am no longer leader": exit. This is needed because a paused process cannot notice its own expiry. The client-go documentation states that it does not guarantee a single acting leader.
5. **On losing leadership, exit the process.** Returning to follower state in place leaves goroutines, timers and caches running from the old term.
6. **Release on shutdown** to make deploys quick. In client-go, `ReleaseOnCancel` is safe only if all guarded work has finished before the context is cancelled.

   Load state only after winning; a follower's warm cache may be behind the last leader's writes.

## Pitfalls

- **Heartbeat in a separate thread** keeps renewing while the worker is deadlocked. Tie renewal to a progress check, or the cluster has a healthy leader that does nothing.
- **Comparing timestamps from two machines.** Judge expiry by locally elapsed time since the record last changed, or let one database clock decide.
- **PostgreSQL session advisory locks through PgBouncer in transaction mode**: the lock stays with a server connection that another client then uses. Use a direct connection or a lease row.
- **Readiness tied to leadership** makes standbys unready, and a rolling update then stalls.
- **Leader placed with its peers** on one node or zone. Spread them.
- **Flapping under load**: leadership moving hourly without crashes points at slow storage or CPU throttling, not at the election code.

## Verify

- `SIGKILL` the leader: record the time until the next one acts and compare with your calculation.
- `SIGSTOP` the leader for longer than the lease, let a successor work, then `SIGCONT`. The old one's next write must be refused, and it must exit.
- Block only the path to the election store. The leader stops work within the renew deadline.
- Graph `leaseTransitions` from `kubectl get lease NAME -o yaml`, and alert when nobody has completed a cycle for two lease durations.

## References

- [client-go leaderelection package](https://pkg.go.dev/k8s.io/client-go/tools/leaderelection)
- [Kubernetes Leases](https://kubernetes.io/docs/concepts/architecture/leases/)
- [Leader election in distributed systems, Amazon Builders' Library](https://aws.amazon.com/builders-library/leader-election-in-distributed-systems/)
- [Generation Clock, Patterns of Distributed Systems](https://martinfowler.com/articles/patterns-of-distributed-systems/generation-clock.html)
