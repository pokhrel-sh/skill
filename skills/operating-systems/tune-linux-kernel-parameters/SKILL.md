---
name: tune-linux-kernel-parameters
description: Choose, apply and prove sysctl and boot parameter changes for networking, memory and limits on Linux servers, and remove cargo-cult settings. Use when logs show listen queue overflows, "nf_conntrack table full", "Too many open files", failed mmap from Elasticsearch, or when reviewing a copied sysctl.conf. Not for long-fat-network TCP throughput; see tune-tcp-for-high-latency-links.
license: MIT
metadata:
  subcategory: linux
  technologies: linux, sysctl, systemd
  stage: optimize
  level: mid
  environment: linux
  tools: sysctl, nstat, ss, vmstat
  outputs: minimal sysctl file with reasons, before and after counters
  related: tune-tcp-for-high-latency-links, understand-linux-oom-killer, diagnose-file-descriptor-exhaustion, harden-linux-servers, establish-performance-baselines
  version: '1.0'
  provenance: original
---

# Tune Linux kernel parameters

End state: a short file in `/etc/sysctl.d/` where each line names the counter that justified it and the value it replaced.

## Workflow

1. **Record the current state**: `sysctl -a > before.txt`, `uname -r`, and the drop-ins from `systemd-analyze cat-config sysctl.d`. Delete keys the running kernel does not have.
2. **Match a symptom to a counter** before touching anything. No moving counter, no change.

   | Symptom | Evidence | Setting |
   |---|---|---|
   | Connects time out under bursts | `nstat -az TcpExtListenOverflows` rising; `ss -ltn` Recv-Q near Send-Q | `net.core.somaxconn` *and* the application's backlog |
   | Outbound connects fail with `EADDRNOTAVAIL` | Many TIME-WAIT to one destination | Connection reuse first, then `net.ipv4.ip_local_port_range` |
   | `nf_conntrack: table full` | `conntrack -S` drops | `net.netfilter.nf_conntrack_max`, and the hash size with it |
   | Write stalls of several seconds | `Dirty` in `/proc/meminfo` oscillating | `vm.dirty_background_bytes`, `vm.dirty_bytes` |
   | Latency spikes with memory "free" | `allocstall_*` in `/proc/vmstat` rising | `vm.watermark_scale_factor` |
   | `mmap` fails with ENOMEM at low RSS | Line count of `/proc/PID/maps` near the limit | `vm.max_map_count` |

3. **Apply one change at runtime** with `sysctl -w`, repeat the load, compare the counter.
4. **Persist** in `/etc/sysctl.d/90-NAME.conf` and load everything with `sysctl --system`.
5. **Reboot one host** and diff again, because ordering problems appear only at boot.

## Decisions

- **`listen()` backlog is the minimum of two numbers.** `somaxconn` has been 4096 since kernel 5.4, so the application's own value (511 in nginx and Redis) is generally the limit. A new `somaxconn` applies only when the program calls `listen()` again.
- **`vm.swappiness` ranges 0 to 200** (since 5.8) and expresses the relative cost of swap against file I/O. With zram or fast swap, values over 100 are reasonable. `0` does not disable swap.
- **`*_ratio` and `*_bytes` are exclusive.** Writing one zeroes the other. On machines with much RAM prefer bytes: 20% of 512 GiB is a long flush.
- **File limits are three layers**: `fs.file-max` system-wide, `fs.nr_open` the per-process ceiling, and `LimitNOFILE=` in the unit. `/etc/security/limits.conf` does not affect systemd services.

## Pitfalls

- **Settings that no longer exist.** `net.ipv4.tcp_tw_recycle` was removed in 4.12 after breaking clients behind NAT. The `kernel.sched_*` latency knobs moved to `/sys/kernel/debug/sched/` in 5.13, and EEVDF replaced most of them in 6.6.
- **`sysctl -p` reads only `/etc/sysctl.conf`**, and some current distributions, Debian 13 among them, ignore that file at boot.
- **Module keys silently skipped.** `net.netfilter.*` and `net.bridge.*` do not exist until the module loads, so boot-time application misses them. Add the module to `/etc/modules-load.d/`.
- **Containers have their own network namespace.** A host value for many `net.*` keys does not reach pods. Set it in the pod's `securityContext.sysctls`; `vm.*` stays host-wide.
- **Raising `tcp_rmem` maxima everywhere** multiplies by connection count and turns into memory pressure.

## Verify

- The justifying counter stops rising under the same load, and p99 latency improved or stayed equal.
- `sysctl -n KEY` inside the service's own namespace: `nsenter -t PID -n sysctl net.core.somaxconn`.
- After a reboot, `sysctl --system` reports no unknown keys and no drift from the file.

## Rollback

Restore single values from `before.txt` with `sysctl -w`. Deleting a drop-in does not revert the live value until reboot.

## References

- [vm sysctls](https://docs.kernel.org/admin-guide/sysctl/vm.html)
- [IP sysctls](https://docs.kernel.org/networking/ip-sysctl.html)
- [sysctl.d(5)](https://www.freedesktop.org/software/systemd/man/latest/sysctl.d.html)
