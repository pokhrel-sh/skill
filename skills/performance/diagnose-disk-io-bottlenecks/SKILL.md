---
name: diagnose-disk-io-bottlenecks
description: Establish whether storage limits a workload, which process and access pattern cause it, and whether the device, volume limits or flushes are to blame. Use when iostat shows high await or 100% util, when writes stall periodically, when a cloud volume slows after hours of good speed, or when fsync dominates commit latency. Not for general blocked-time analysis; see profile-off-cpu-waits.
license: MIT
metadata:
  subcategory: io
  technologies: linux, fio, nvme, ebs
  stage: debug
  level: senior
  environment: linux
  tools: iostat, biolatency, pidstat, fio
  outputs: device and process breakdown, saturation verdict, before and after latency
  related: profile-off-cpu-waits, build-async-io-with-io-uring, diagnose-slow-database-in-production, trace-kernel-with-ftrace-and-perf
  version: '1.0'
  provenance: original
---

# Diagnose disk I/O bottlenecks

Prove three things in turn: applications are really waiting on I/O, the device is at a limit, and a named process causes it.

## Baseline

Capture during a slow and a normal period, over the same length:

```bash
iostat -xz 1 30
cat /proc/pressure/io
pidstat -d 1 10
```

Pressure stall information is the best first number: `some avg10` is the share of the last ten seconds in which at least one task was stalled on I/O. Near zero means storage is not your problem, whatever `iostat` shows.

## Reading iostat

- **`%util` at 100% does not mean saturated** on NVMe, RAID or cloud volumes, which serve requests in parallel. It means at least one request was in flight all the time.
- **`r_await` and `w_await`** include queueing. Compare with the device's unloaded latency: around 0.1 ms for local NVMe, about 1 ms or less to a few milliseconds for network volumes, 5 to 15 ms for spinning disks.
- **`aqu-sz`** rising together with await, at constant IOPS, is real saturation.
- **`rareq-sz`**: 4 to 16 KB is random access, 128 KB and more is sequential. A database scan that shows tiny requests has lost its read-ahead.

## Workflow

1. **Look at the distribution**: `biolatency-bpfcc -D 10 1`. Two humps mean cache hits and media, or reads stuck behind flushes. Averages hide both.
2. **Check imposed limits before the hardware.** Cloud volumes cap IOPS, throughput and often burst credits; the instance has its own separate cap. A plateau at a round number is a limit. Containers may carry `io.max`.
3. **Find the process and file**: `biotop-bpfcc`, then `ext4slower-bpfcc 10` or `xfsslower-bpfcc 10`. Writes are often attributed to kernel flush threads, not to whoever dirtied the pages.
4. **Match the pattern to a fix**:
   - Many small reads: index, batch, raise read-ahead, add memory for cache.
   - Many `fsync` calls: group commits, or put the log on its own device.
   - Periodic write stalls: dirty pages accumulate and flush at once. Lower `vm.dirty_background_bytes` so that flushing starts early.
   - A batch job hurting others: limit it with `io.max` in its cgroup. `ionice` has no effect under the `none` scheduler, the usual setting for NVMe.
5. **Measure the ceiling with fio** in a scratch file on the same volume, matching block size, depth and read share:

   ```bash
   fio --name=rand --filename="$SCRATCH/fio.dat" --size=8G --rw=randrw --rwmixread=70 \
       --bs=8k --iodepth=32 --ioengine=libaio --direct=1 --runtime=120 --time_based --group_reporting
   ```

   Never point `--filename` at a device or an existing file: writes destroy its content.

## Pitfalls

- **Benchmarks without `--direct=1`** measure RAM. Those shorter than the burst period measure credits.
- **Volumes restored from snapshots** read slowly on first touch until every block has been fetched.
- **`iowait`** falls when other work keeps CPUs busy. It is not a measure of disk load.
- **Consumer SSDs** slow sharply once their fast cache fills, and `fsync` on drives without power-loss protection can take milliseconds.

## Verify

- Application latency, PSI and await, before and after, at the same offered load.
- Observed peak stays below about 70% of the measured ceiling.
- Rerun the trigger (backup, compaction, report) alongside normal traffic, not alone.

## References

- [iostat manual](https://man7.org/linux/man-pages/man1/iostat.1.html)
- [Linux pressure stall information](https://docs.kernel.org/accounting/psi.html)
- [fio documentation](https://fio.readthedocs.io/en/latest/fio_doc.html)
