---
name: implement-system-call-interface
description: Design and implement the user-to-kernel boundary, covering SYSCALL/SVC entry, argument validation, user memory copies, error returns and ABI evolution. Use when user programs crash on return from a syscall, RCX or R11 is corrupted, kernel code dereferences user pointers directly, or a syscall needs new arguments without breaking old binaries. Not for filtering syscalls; see configure-seccomp-and-landlock.
license: MIT
metadata:
  subcategory: kernel
  technologies: x86-64, aarch64, c, rust, assembly
  stage: design
  level: senior
  environment: kernel
  tools: qemu, gdb, fuzzer
  outputs: entry stub, user copy helpers, syscall table, ABI rules, fuzz harness
  related: implement-page-tables-and-paging, implement-preemptive-scheduler, configure-seccomp-and-landlock, trace-syscalls-with-strace
  version: '1.0'
  provenance: original
---

# Implement a system call interface

End state: any register values and any pointers from user space produce a defined result or an error code, never a kernel fault, and the calls can grow without breaking compiled programs.

## Workflow

1. **Program the entry registers (x86-64).** `STAR` holds selectors, `LSTAR` the entry address, `SFMASK` the flags to clear. Mask at least IF, DF, TF and AC.
2. **Order the GDT for `SYSRET`.** It loads CS from `STAR[63:48] + 16` and SS from `+ 8`, so user data must sit immediately *before* 64-bit user code.
3. **Survive the first instructions.** `SYSCALL` does not switch stacks: you arrive in ring 0 on the user's RSP. Do `swapgs`, stash RSP in per-CPU storage, load the kernel stack, and only then push. NMI, double fault and machine check need IST stacks because they can land inside that window.
4. **Dispatch.** Bound-check the full 64-bit number, then clamp the index so that a mispredicted check cannot read past the table (Spectre v1; Linux uses `array_index_nospec`).
5. **Touch user memory only through copy helpers.** They check that the range is below the user limit without overflow, open SMAP with `stac`, and register a fixup so that a fault returns an error instead of a panic.
6. **Copy once, then validate the copy.** Reading a length twice from user memory lets another thread change it between check and use.
7. **Return errors in-band**: values from -4095 to -1 are errors, everything else is a result. That leaves addresses usable as return values.

## Decisions

| Need | Do |
|---|---|
| Room for future options | A `flags` argument from day one, and reject unknown bits with `EINVAL`. If they are ignored today, programs will pass garbage and you can never use them |
| Many or growing parameters | A struct pointer plus its size. Accept a shorter struct by zero-filling, and a longer one only if the unknown tail is all zero |
| Returning a kernel object | A handle in a per-process table with rights attached, never an address |
| Blocking calls | Define interruption now: restart transparently, or return a distinct error |

## Pitfalls

- **`SYSCALL` destroys RCX and R11** because it saves RIP and RFLAGS there. User wrappers must list both as clobbered; the fourth argument travels in R10 for the same reason.
- **`SYSRET` with a non-canonical RCX** faults in ring 0 on Intel CPUs, with the user's stack already loaded. This was CVE-2012-0217. Check RCX, or return with `IRETQ` when anything looks unusual.
- **Structure padding leaks kernel stack** to user space. Zero the whole struct before filling fields.
- **32-bit and 64-bit layouts differ** if a struct contains pointers, `long`, or a 64-bit field after a 32-bit one. Use fixed-width types and explicit padding.
- **Time-of-check races on paths.** Resolve once to an object and operate on that object.
- **Unbalanced `swapgs`** on an exception taken in the entry path runs the kernel with a user-controlled GS base.

## Verify

- Call each entry with null, kernel, non-canonical, unmapped, read-only and page-straddling pointers. All return the fault error, and the kernel log stays empty.
- Fuzz numbers and arguments randomly for hours under QEMU, with a second thread rewriting the argument buffers.
- Set the user RIP to the last canonical page and return from a syscall there.
- Single-step a user program across the instruction with the trap flag set; the kernel must not trap on entry.
- Run a binary built against the older struct on the new kernel, and the reverse.

## References

- [Linux: adding a new system call](https://docs.kernel.org/process/adding-syscalls.html)
- [Linux x86-64 entry code notes](https://docs.kernel.org/arch/x86/entry_64.html)
- [System V AMD64 psABI](https://gitlab.com/x86-psABIs/x86-64-ABI)
