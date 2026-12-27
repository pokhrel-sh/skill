---
name: debug-linux-kernel-panics
description: 'Find the cause of a Linux oops, panic, hang or soft lockup from serial logs, pstore, kdump vmcores and decoded stack traces. Use when a host reboots by itself, logs "Kernel panic - not syncing", "Attempted to kill init", "BUG: unable to handle page fault", "soft lockup" or "unable to mount root fs". Not for user-space segfaults; see debug-native-crashes-from-core-dumps.'
license: MIT
metadata:
  subcategory: linux
  technologies: linux, kdump, crash, drgn
  stage: debug
  level: senior
  environment: linux
  tools: crash, drgn, decode_stacktrace.sh, addr2line, netconsole
  outputs: decoded trace, root cause, crash capture setup
  related: understand-linux-oom-killer, write-linux-kernel-modules, trace-kernel-with-ftrace-and-perf, debug-native-crashes-from-core-dumps, bisect-regressions-with-git
  version: '1.0'
  provenance: original
---

# Debug Linux kernel panics

End state: the first failure is identified by source line and by the state that led there, and the next occurrence will be captured in full.

## Workflow

1. **Recover the evidence.** Check `/sys/fs/pstore`, `/var/lib/systemd/pstore`, `/var/crash`, the BMC serial-over-LAN log and `journalctl -k -b -1`. The journal usually misses the last seconds, because a dying kernel cannot flush to disk.
2. **Find the first report, not the last.** After one oops the kernel is unreliable, and later traces are often consequences. Look for the lowest number in `Oops: 0002 [#1]`.
3. **Read the taint flags** on the `Tainted:` line: `P`/`O` proprietary or out-of-tree module, `M` machine check, `D` an earlier oops, `W` an earlier warning, `B` a bad page. `M` sends you to hardware logs before any code.
4. **Decode it** with the exact debug build:

   ```bash
   ./scripts/decode_stacktrace.sh /usr/lib/debug/boot/vmlinux-$KVER auto < oops.txt
   ./scripts/faddr2line vmlinux 'tcp_ack+0x3f1/0x1700'
   ```

   Lines with a leading `?` are stale stack contents, not callers.
5. **Interpret the bad address** using the table below.
6. **Reproduce with instrumentation**: KASAN for memory errors, `PROVE_LOCKING` for deadlocks, KCSAN for races. The KASAN report names the freeing stack, which an ordinary oops never shows.
7. **Open the vmcore** with `crash vmlinux vmcore` or `drgn -c vmcore`: `bt -a`, `log`, `ps -m`, `struct TYPE ADDR`.

## Decisions

| Seen | Usual meaning |
|---|---|
| Address below `0x1000` | Null pointer plus a member offset; `pahole` finds the field |
| `6b6b6b6b...` | Slab poison: use after free |
| `dead000000000100` / `dead000000000122` | List poison: entry deleted twice, or used after deletion |
| `unknown-block(0,0)` while mounting root | Storage driver missing from the initramfs, or a wrong `root=` |
| `Attempted to kill init! exitcode=0x00000100` | Not a kernel bug. PID 1 exited with status 1; `0x7f00` is "command not found", `0x0b` a segfault |
| `soft lockup - CPU#N stuck` | Kernel loop without rescheduling. In a VM it can be the host stealing the CPU |
| `hung_task` | A task in D state over 120 s: blocked I/O or a lock. The named task is the victim |

## Pitfalls

- **A panic with nothing on the screen** is often the console level or a missing `console=ttyS0,115200`. The last `console=` on the command line becomes `/dev/console`.
- **kdump that never worked.** `crashkernel=` too small makes the capture kernel itself run out of memory. Test it before you need it.
- **Mismatched vmlinux** decodes without complaint to wrong lines. Compare the build ID from `file vmlinux` with the one in the log.
- **`panic_on_oops=0`** keeps a corrupted host running, and may corrupt data. Production hosts with failover should set it to 1, with `kernel.panic=10` to reboot.

## Verify

- On a maintenance host, `echo c > /proc/sysrq-trigger` crashes it immediately. A vmcore must appear after reboot, and `crash` must open it.
- The proposed cause explains the faulting address, the registers and the timing, not only the function name.
- The original trigger runs for longer than the previous mean time to failure on the fixed kernel, with KASAN enabled at least once.

## References

- [Bug hunting](https://docs.kernel.org/admin-guide/bug-hunting.html)
- [kdump](https://docs.kernel.org/admin-guide/kdump/kdump.html)
- [Tainted kernels](https://docs.kernel.org/admin-guide/tainted-kernels.html)
- [KASAN](https://docs.kernel.org/dev-tools/kasan.html)
