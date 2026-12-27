---
name: optimize-for-numa
description: Place threads and memory on multi-socket or multi-node-per-socket machines so data is local, using numactl, first touch and per-node replicas. Use when performance drops once a job spans sockets, varies widely between identical runs, or when a process is OOM-killed with free memory on another node. Not for single-node cache layout; see optimize-cpp-cache-locality.
license: MIT
metadata:
  subcategory: shared-memory
  technologies: linux, numactl, openmp
  stage: optimize
  level: senior
  environment: linux
  tools: numactl, numastat, perf
  outputs: topology map, placement policy, before and after locality metrics
  related: parallelize-loops-with-openmp, analyze-memory-bandwidth-limits, optimize-cpp-cache-locality, understand-virtual-memory-and-rss, interpret-hardware-performance-counters
  version: '1.0'
  provenance: original
---

# Optimise for NUMA

End state: most memory accesses are local, runs repeat within a few percent, and the placement is set by configuration instead of luck.

## Baseline

```bash
numactl --hardware            # nodes, sizes, free memory, distances
lscpu | grep -i numa
numastat -p "$PID"            # resident memory of the process per node
perf stat -e node-loads,node-load-misses -p "$PID" sleep 10
```

One socket may hold several nodes: AMD's NPS setting and Intel's sub-NUMA clustering are firmware options, so read the topology and do not count sockets. Record runtime over ten runs, with the spread. High variance with an uneven `numastat -p` is the signature of accidental placement. The generic `node-*` events do not exist on every CPU; use the vendor's memory counters if `perf` says not supported.

## Try the cheap experiments first

| Command | If it is faster than the default |
|---|---|
| `numactl --cpunodebind=0 --membind=0 ./app` | The job fits one node, so run several copies, one per node |
| `numactl --interleave=all ./app` | One node's memory controller was the bottleneck; fix first touch |
| `numactl --localalloc` plus pinned threads | Threads were migrating away from their data |

Interleaving is a remedy for hot spots, not a target. It guarantees that most accesses are remote.

## Workflow

1. **Pin threads.** Placement of memory means nothing if the scheduler moves the reader.
2. **Initialise in parallel with the same schedule as the compute loop.** Linux places a page on the node of the thread that first writes it. `malloc` followed by a serial `memset` puts everything on one node, and so does a `std::vector` constructor.
3. **Split by node, then by thread**: one process or arena per node is simpler than fine-grained placement and usually gets most of the gain.
4. **Replicate small read-only tables** once per node. Leave rarely used data alone.
5. **Move existing pages** with `mbind` and `MPOL_MF_MOVE`, or `move_pages`, only when initialisation is outside your control.

## Pitfalls

- **`--membind` is strict.** When the node fills, the kernel reclaims, swaps or kills the process although other nodes are empty. Use `--preferred` unless failure is what you want.
- **Huge pages enlarge the unit of placement.** With 2 MB pages, neighbouring threads' data shares a page, and the first toucher wins it all.
- **Allocator reuse defeats first touch.** Memory returned by `free` keeps its old node, so a second phase with a different thread layout inherits the wrong placement.
- **Automatic NUMA balancing** (`kernel.numa_balancing`) migrates pages by sampling faults. It helps unpinned workloads and adds jitter to pinned ones; test both.
- **Page cache counts too.** Reading a large file first can fill node 0 and push your allocations elsewhere, which shows up as `numa_miss`.
- **Containers inherit cpusets.** A quota without a cpuset gives CPU time on any node; check `Cpus_allowed_list` and `Mems_allowed_list` in `/proc/self/status`.

## Verify

- `numastat -p` shows memory split as designed, and `/proc/PID/numa_maps` shows `N0=` and `N1=` counts matching for each large mapping.
- The remote share of loads fell against the baseline, not only the wall time.
- Repeat the ten-run series; the spread should shrink as well as the median.
- Re-test after a firmware or kernel update, since the node count may have changed underneath the script.

## References

- [Linux NUMA memory policy](https://docs.kernel.org/admin-guide/mm/numa_memory_policy.html)
- [numactl manual](https://man7.org/linux/man-pages/man8/numactl.8.html)
- [numastat manual](https://man7.org/linux/man-pages/man8/numastat.8.html)
