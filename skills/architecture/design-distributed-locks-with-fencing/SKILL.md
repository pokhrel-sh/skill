---
name: design-distributed-locks-with-fencing
description: Choose between no lock, a conditional write and a distributed lock, and add fencing tokens so an expired holder cannot corrupt data. Use when code uses Redis SETNX or Redlock around a critical section, when two workers processed the same item despite a lock, when a lock expires mid-job, or when a crashed holder blocks everyone. Not for long-lived single-leader roles; see design-leader-election-and-leases.
license: MIT
metadata:
  subcategory: distribution
  technologies: redis, etcd, postgresql, s3
  stage: design
  level: senior
  environment: distributed system
  tools: redis-cli, sql client
  outputs: lock decision, acquire and release code, fencing check at the resource, pause test
  related: design-leader-election-and-leases, resolve-lock-contention, implement-idempotency-keys, choose-redis-data-structures, design-idempotent-distributed-operations
  version: '1.0'
  provenance: original
---

# Design distributed locks with fencing

End state: either the lock is only an optimisation and a double run is harmless, or the protected resource itself rejects a stale holder.

## Decisions

**First ask what breaks if two holders run at once.**

- Only waste (two workers render the same thumbnail): a single Redis key with expiry is enough. Stop here.
- Corruption or double payment: the lock service cannot protect you alone. A process can stall after checking its lock, for garbage collection, CPU throttling, a VM migration or a slow network, and resume after expiry. No expiry length removes this.

**Then try to remove the lock.**

| Resource | Lock-free alternative |
|---|---|
| Rows in one database | `UPDATE ... WHERE version = $n`, a unique constraint, or `SELECT ... FOR UPDATE` |
| Work queue in PostgreSQL | `FOR UPDATE SKIP LOCKED` |
| Object storage | Conditional writes, such as S3 `If-Match` with an ETag or `If-None-Match: *` |
| DynamoDB item | `ConditionExpression` |
| External API | Its idempotency key |

A lock is justified when the critical section spans several resources or a slow external call.

## Workflow

1. **Get a token that only increases** with the lock. Suitable: etcd's creation revision of the lock key, a ZooKeeper lock node's `czxid`, or an epoch column in a PostgreSQL lock row. A random Redis lock value proves ownership at release but has no order, so it cannot fence. A Redis `INCR` counter can go backwards after failover, because replication is asynchronous.
2. **Pass the token to the resource and check it atomically with the write.**

   ```sql
   UPDATE files
      SET body = $1, fence = $2
    WHERE id = $3 AND fence < $2;
   ```

   Use `<=` instead if one holder writes several times under one token. No row updated means the lock was lost, so abort and do not retry blindly.
3. **If the resource cannot check a token** (a printer, a legacy API), say so in the design. Reduce the odds with a short critical section and a deadline check directly before the call, and rely on reconciliation.
4. **Acquire atomically with expiry**: `SET lock:invoice:19 RANDOM_VALUE NX PX 30000`. Separate `SETNX` and `EXPIRE` calls leave an immortal lock after a crash in between.
5. **Release only your own.** From Redis 8.4, `DELEX key IFEQ value`; before that, a Lua script that compares and deletes. A plain `DEL` after a stall removes the next holder's lock.
6. **Size the expiry** from the measured p99.9 of the work, and renew at about a third of it. Stop work when a renewal fails.
7. **Wait with jitter and a limit**, and record wait time. Long waits indicate that the lock covers too much.

## Pitfalls

- **Redlock used for correctness.** Its own documentation tells you to implement fencing, and notes that a wall-clock jump can let two clients hold a lock.
- **The lock taken inside a database transaction and released before commit.** The next holder reads old rows. Release after commit.
- **One coarse key** such as `lock:orders` serialises the business. Lock the entity.
- **Two locks taken in different orders** deadlock until expiry, which appears as periodic stalls exactly as long as the timeout. Sort keys first.
- **Reentrancy assumed.** A retry within the same process waits for itself.

## Verify

- Pause the holder with `kill -STOP` past the expiry, let a second worker finish, then resume it. The stale write must affect zero rows.
- Fail over Redis while a lock is held, and state what the system does with two holders.
- Crash between acquire and release, and measure how long others wait.
- Count fencing rejections in production. A steady trickle proves both the hazard and the protection.

## References

- [How to do distributed locking, Martin Kleppmann](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html)
- [Redis: distributed locks](https://redis.io/docs/latest/develop/clients/patterns/distributed-locks/)
- [etcd versus other key-value stores: locks and revisions](https://etcd.io/docs/v3.6/learning/why/)
