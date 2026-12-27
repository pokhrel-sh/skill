---
name: debug-native-crashes-from-core-dumps
description: Get a usable core dump from a crashed Linux or macOS process, match it with symbols, and read the faulting instruction, address and heap state to find the cause. Use when a service died with SIGSEGV, SIGABRT, SIGBUS or exit code 139 or 134, no core file appears, containers lose dumps, or the backtrace is all question marks. Not for live stepping; see debug-with-gdb-and-lldb.
license: MIT
metadata:
  subcategory: debugging
  technologies: c, c++, rust, linux, macos
  stage: debug
  level: senior
  environment: linux
  tools: gdb, coredumpctl, debuginfod
  outputs: annotated backtrace, root cause, dump collection setup
  related: debug-with-gdb-and-lldb, find-memory-bugs-with-sanitizers, record-and-replay-with-rr, inspect-elf-macho-and-pe-binaries, debug-windows-with-windbg
  version: '1.0'
  provenance: original
---

# Debug native crashes from core dumps

End state: a core that matches its exact binary and debug files, a statement of what the CPU was doing and with which bad value, and a cause supported by the memory contents.

## Get the core

1. Read where dumps go: `cat /proc/sys/kernel/core_pattern`. It is **global to the host**; a container cannot have its own.
   - Starts with `|`: a program receives it. On systemd hosts use `coredumpctl list`, then `coredumpctl dump PID -o core`. `RLIMIT_CORE` is not enforced for pipes.
   - A relative path: written to the process's working directory, *inside the container's mount namespace*, where it disappears with the pod. Use an absolute path that is a mounted volume.
2. If nothing was written, check in this order: `ulimit -c` is 0, directory not writable, disk full, program is setuid or has file capabilities (`fs.suid_dumpable`), or `prctl(PR_SET_DUMPABLE, 0)`.
3. If it is truncated, look at systemd's `ProcessSizeMax` and `ExternalSizeMax`, and at the volume size. gdb warns that the core "is truncated"; stacks may still be readable.
4. Shrink huge dumps by marking caches `MADV_DONTDUMP`, not by lowering the limit. File-backed mappings are left out by the default `coredump_filter` (0x33), so gdb needs the same library files.

A core holds secrets and user data. Restrict access and set a retention time.

## Match symbols

```bash
eu-unstrip -n --core core            # build IDs of everything mapped
readelf -n ./server | grep 'Build ID'
DEBUGINFOD_URLS="https://debuginfod.elfutils.org/" gdb ./server core
```

If IDs differ you are reading fiction. Rebuilding the same commit is not enough unless builds are reproducible, so archive debug files for every release. For container images, extract the root filesystem and `set sysroot DIR` before loading the core.

## Workflow

1. Take the facts of the fault:

   ```text
   (gdb) p $_siginfo.si_signo
   (gdb) p $_siginfo._sifields._sigfault.si_addr
   (gdb) x/3i $pc
   (gdb) info registers
   (gdb) thread apply all bt
   ```

2. Interpret the address.

   | Evidence | Likely cause |
   |---|---|
   | `si_addr` small (under a page or so) | Null pointer plus member offset; match it with `ptype /o` |
   | `si_addr` 0, but the register holds a large odd value (x86-64) | Non-canonical address. The CPU does not report it, so read the register: often ASCII text or freed-memory data |
   | Address just below a thread's stack, fault on `push` or `call` | Stack overflow: recursion or a large local array |
   | `$pc` is itself 0 or unmapped | Call through a bad function pointer or a deleted object's vtable |
   | `SIGABRT` with `malloc` frames | Heap corrupted **earlier**. The aborting thread is a victim |
   | `SIGBUS` | Truncated mapped file, full `/dev/shm`, or misalignment |
   | `SIGILL` | `__builtin_trap`, UBSan trap, or an instruction the CPU lacks |

3. Move up to the first frame of your own code and question each variable: `info locals`, `p *obj`, `x/8gx obj`. Freed glibc chunks contain list pointers in their first 16 bytes.
4. For aborts read the message: `p *(char**)&__abort_msg` in glibc, or the `what()` in the terminate handler's frame.
5. For heap corruption, do not go on with the core. Reproduce under AddressSanitizer or rr, which stop at the first bad write.

## Pitfalls

- With optimisation the reported line can be off, and tail calls remove frames. Trust `$pc` disassembly over line numbers.
- `??` frames usually mean missing unwind data or a wrong library. A smashed stack looks the same; `x/64a $sp` finds return addresses by hand.
- A crash handler that logs and then calls `exit` hides the core. Re-raise with the default action.
- macOS writes `.ips` crash reports to `~/Library/Logs/DiagnosticReports`; symbolicate with `atos` and the dSYM of the same UUID. Full cores need `ulimit -c unlimited` and a writable `/cores`.

## Verify

- Send `kill -SEGV` to a staging instance and follow the whole chain: collected, build ID matched, line numbers shown.
- The explanation predicts every abnormal value in the dump. If one register does not fit, keep looking.
- A regression test triggers the fault before the fix.

## References

- [core(5)](https://man7.org/linux/man-pages/man5/core.5.html)
- [coredumpctl(1)](https://man7.org/linux/man-pages/man1/coredumpctl.1.html)
- [debuginfod](https://sourceware.org/elfutils/Debuginfod.html)
