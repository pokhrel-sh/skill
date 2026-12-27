---
name: configure-seccomp-and-landlock
description: Confine a Linux program with seccomp-bpf syscall filters and Landlock path, network and IPC rules, from inside the program or its launcher. Use when a parser or plugin host should lose privileges after startup, a process dies with SIGSYS or "Bad system call", or a glibc upgrade breaks a filter. Not for namespaces and limits; see isolate-processes-with-namespaces-and-cgroups.
license: MIT
metadata:
  subcategory: linux
  technologies: linux, seccomp, landlock, libseccomp
  stage: implement
  level: senior
  environment: linux
  tools: strace, libseccomp, ausearch, systemd-analyze
  outputs: syscall policy, landlock ruleset, denial tests
  related: isolate-processes-with-namespaces-and-cgroups, design-security-boundaries-and-sandboxing, trace-syscalls-with-strace, harden-container-runtime
  version: '1.0'
  provenance: original
---

# Configure seccomp and Landlock

End state: after initialisation the process holds only the system calls, paths and ports it needs, denials are observable, and the policy degrades predictably on older kernels.

## Decisions

- **Landlock decides on objects, seccomp on calls.** seccomp cannot inspect a path: it sees a pointer, and memory can change after the check. Restrict files with Landlock and shrink the kernel attack surface with seccomp.
- **`EPERM`, `ENOSYS` or kill.** Kill for calls that signal an exploit (`ptrace`, `kexec_load`). Return `ENOSYS` for new or unknown calls, so that libc falls back to the older one; `EPERM` there breaks programs, as happened with `clone3` and `faccessat2`.
- **For a systemd service**, `SystemCallFilter=@system-service` plus `SystemCallErrorNumber=` may be all you need. Check with `systemd-analyze security UNIT`.

## Workflow

1. **Split start-up from work.** Open files, sockets and libraries first, then restrict. Locale, NSS, DNS and `dlopen` run lazily, so force them before the lock-down.
2. **Learn the calls**: run the full test suite under `strace -f -c`, or with `SECCOMP_RET_LOG` as the default action, and collect from the audit log. Include error paths and the allocator under memory pressure.
3. **Call `prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)`**, which both mechanisms need when unprivileged.
4. **Build the filter with libseccomp**, not raw BPF. It checks the architecture for you; without that check a 32-bit or x32 call with a different number passes. Load it with `SECCOMP_FILTER_FLAG_TSYNC` so that existing threads are covered.
5. **Build the Landlock ruleset for the running ABI.** Query it with `landlock_create_ruleset(NULL, 0, LANDLOCK_CREATE_RULESET_VERSION)` and mask off rights the kernel lacks.

   | ABI | Adds |
   |---|---|
   | 1 (5.13) | File system rights |
   | 2 (5.19) | Rename and link across directories |
   | 3 (6.2) | Truncate |
   | 4 (6.7) | TCP bind and connect |
   | 5 (6.10) | ioctl on devices |
   | 6 (6.12) | Abstract UNIX sockets and signals |

6. **Apply Landlock before seccomp**, unless the filter allows the `landlock_*` calls.

## Pitfalls

- **Rights you do not list as handled stay allowed.** An ABI 1 ruleset lets the process truncate files it "cannot write".
- **Already open descriptors keep their access.** Close inherited ones with `close_range` before restricting.
- **Landlock covers only the calling thread** and its future children, unless the kernel offers the thread-sync flag (ABI 8). Restrict before spawning a pool.
- **A denied cross-directory rename returns `EXDEV`**, so tools silently fall back to copying.
- **Filters are inherited and only tighten.** A parent's filter applies to every program it starts, and at most 16 Landlock layers stack before `E2BIG`.
- **A `RET_TRACE` policy must not allow `ptrace` inside the sandbox.** The filter is not run again after the tracer returns, so a sandboxed tracer can rewrite an approved call.
- **vDSO calls never reach seccomp**, until a VM clock-source change turns `clock_gettime` into a real call and the process dies in production only.

## Verify

- `grep Seccomp /proc/PID/task/*/status` prints 2 for each thread, and `NoNewPrivs: 1`.
- A negative test per rule: open `/etc/passwd`, connect outwards, `execve` a shell. Each returns the intended error.
- Find a killed call with `ausearch -m SECCOMP -ts recent`, then `ausyscall NUMBER`.
- Run the test suite on each libc and architecture you ship, and on a kernel without Landlock, where the program must log the missing protection rather than hide it.

## References

- [seccomp filter](https://docs.kernel.org/userspace-api/seccomp_filter.html)
- [Landlock: unprivileged access control](https://docs.kernel.org/userspace-api/landlock.html)
- [seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html)
