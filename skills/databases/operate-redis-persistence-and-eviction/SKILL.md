---
name: operate-redis-persistence-and-eviction
description: Configure Redis memory limits, eviction policy, RDB and AOF durability, and safe restarts for cache or primary-data use. Use when "OOM command not allowed when used memory > 'maxmemory'" or "MISCONF Redis is configured to save RDB snapshots" appears, when data vanished after a restart, when keys disappear early, or when the process is killed by the kernel during a save.
license: MIT
metadata:
  subcategory: nosql
  technologies: redis, valkey
  stage: operate
  level: mid
  environment: linux
  tools: redis-cli
  outputs: redis.conf settings, memory budget, backup procedure, alerts
  related: choose-redis-data-structures, prevent-cache-stampedes, fail-over-database-replicas, verify-backups-by-restoring
  version: '1.0'
  provenance: original
---

# Operate Redis persistence and eviction

End state: the instance has a declared role (cache or store), a memory ceiling below what the host can survive during a fork, and a restart that has been rehearsed.

## Decisions

Never mix the two roles in one instance: eviction and durability settings apply to the whole server.

| Role | `maxmemory-policy` | Persistence |
|---|---|---|
| Cache | `allkeys-lru`; `allkeys-lfu` if a stable popular set is flushed out by scans | None, or RDB for warm restarts |
| Sessions, tolerable to lose a second | `noeviction` | AOF `everysec` plus RDB |
| Queue, locks, primary data | `noeviction` | AOF, replicas, and `min-replicas-to-write` |

The defaults fit neither role: no memory limit on 64-bit hosts, `noeviction`, and RDB snapshots only (`appendonly no`).

## Workflow

1. **Budget memory.** A save or AOF rewrite forks, and pages written during it are duplicated. With heavy writes, set `maxmemory` near 50-60 percent of RAM; for a read-mostly cache without persistence, 75-80 percent is reasonable. Replication and AOF buffers are **not counted** toward the limit, so check `mem_not_counted_for_evict` in `INFO memory`.
2. **Prepare the host**: `vm.overcommit_memory=1`, and transparent huge pages disabled. Without the first, the fork can fail although memory appears free; the second multiplies copy-on-write cost and latency.
3. **Turn on AOF on a live server without losing data**, in this order:

   ```bash
   redis-cli CONFIG SET appendonly yes
   redis-cli INFO persistence | grep -E 'aof_rewrite_in_progress|aof_last_bgrewrite_status'
   redis-cli CONFIG REWRITE
   ```

   Wait for the rewrite to end with status `ok` before any restart. Editing the config file and restarting instead makes Redis load an empty AOF and ignore `dump.rdb`.
4. **Back up.** Copying `dump.rdb` while running is safe, as it is replaced atomically. From 7.0 the AOF is a *directory* (`appenddirname`): set `auto-aof-rewrite-percentage 0`, confirm that no rewrite is running, copy, then restore the setting. Version 8.10 adds a `BACKUP` command family that handles this.
5. **Protect acknowledged writes** on a primary with replicas: `min-replicas-to-write 1` and `min-replicas-max-lag 10` stop an isolated primary from accepting writes for long.

## Pitfalls

- **A primary without persistence that restarts automatically wipes its replicas.** It returns empty, and the replicas dutifully synchronise to nothing. Disable auto-restart, or keep persistence on.
- **`volatile-*` policies behave as `noeviction`** when no key has a TTL, which leads to OOM errors despite an eviction policy being set.
- **MISCONF is a disk or fork failure**, not a Redis bug. Writes stop because `stop-writes-on-bgsave-error` is on. Read the log for the reason instead of disabling the check.
- **Memory does not fall after deletions.** The allocator keeps fragmented pages; compare `used_memory` with `used_memory_rss`, and consider `activedefrag`.
- **`appendfsync always`** makes latency depend on the disk. `everysec` can lose about a second, and stalls when the disk is saturated by a rewrite.
- **Replicas ignore `maxmemory` by default** and can use more memory than the primary, for example through client buffers.
- **Managed services** often disable `CONFIG` and reserve memory for you. Read their parameter group rather than copying these figures.

## Verify

- Kill the process with SIGKILL during a write load in staging, restart it, and count acknowledged writes that are missing. The number must match the role's stated tolerance.
- Fill a test instance to the limit, and confirm eviction or an error as designed.
- Load last night's backup into a clean instance and compare `DBSIZE`.
- Alert on `evicted_keys` rate, `rdb_last_bgsave_status`, `latest_fork_usec`, and the hit ratio.

## References

- [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Key eviction](https://redis.io/docs/latest/develop/reference/eviction/)
- [Replication safety when persistence is off](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
