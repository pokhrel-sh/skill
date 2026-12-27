---
name: implement-preemptive-scheduler
description: Implement preemptive multitasking in a kernel with context switching, run queues, blocking, wakeups and SMP balancing. Use when tasks stop switching after the first tick, a sleeping thread never wakes, registers or FPU state leak between threads, or two CPUs run one task. Not for user-space thread pools; see implement-work-stealing-schedulers.
license: MIT
metadata:
  subcategory: kernel
  technologies: c, rust, x86-64, aarch64, assembly
  stage: implement
  level: senior
  environment: kernel
  tools: qemu, gdb
  outputs: context switch, run queue, wait queues, scheduler stress test
  related: implement-system-call-interface, implement-work-stealing-schedulers, choose-synchronization-primitives, use-atomics-and-memory-ordering, design-freertos-task-architecture
  version: '1.0'
  provenance: original
---

# Implement a preemptive scheduler

End state: runnable threads share the CPU by policy, blocked threads cost nothing, and a wakeup cannot be lost however the race falls.

## Workflow

1. **Write the switch as an ordinary function call.** Save only callee-saved registers and the stack pointer; the compiler already spilled the rest at the call site. The interrupt entry saved the full user frame separately.
2. **Forge the first frame of a new thread** so that the switch "returns" into a trampoline. That trampoline must finish what a normal switch finishes: release the run-queue lock and restore the interrupt state. Forgetting it is why new threads run once with interrupts off.
3. **Acknowledge the timer before switching away.** If the end-of-interrupt write comes after the switch, the outgoing thread carries it to sleep and the local APIC delivers no further ticks at that priority.
4. **Do not switch inside the handler.** Set a `need_resched` flag, then act on it at interrupt exit when the preemption count is zero. Spinlocks raise that count.
5. **Update per-CPU state in the switch**: current-thread pointer, kernel stack in `TSS.RSP0` and in the syscall entry slot, address space, TLS base.
6. **Block with the prepare-check-sleep pattern**: add yourself to the wait queue, set the state to blocked, re-check the condition, then schedule. Checking first and marking second loses a wakeup that lands between.
7. **Add a second CPU last.** Give each CPU its own queue and lock, and take two queue locks in address order.

## Decisions

- **Policy**: start with fixed-slice round robin, because its bugs are visible. Move to weighted virtual time when tasks need unequal shares. Linux replaced CFS with EEVDF in 6.6, so older `vruntime`-only write-ups no longer describe it.
- **Waking sleepers under virtual time**: clamp the woken task near the queue's current minimum. Keeping its old value lets it monopolise the CPU until it catches up.
- **FPU state**: save eagerly with `XSAVE` on every switch between user threads. Lazy restore leaked registers through speculation (CVE-2018-3665).
- **Tick or tickless**: a periodic tick is fine until idle power or jitter matters. Program one-shot deadlines later.

## Pitfalls

- **Task picked up while still being saved.** A thread is on the run queue as soon as it is woken, but its registers are only valid once the previous CPU finished saving them. Keep an `on_cpu` flag, cleared with release semantics after the save, and have the other CPU wait for it.
- **Idle race.** `sti` followed later by `hlt` can sleep through the wakeup. The two must be adjacent; x86 delays interrupts by one instruction after `sti`.
- **A thread cannot free its own stack.** Let the next thread, or a reaper, release it after the switch.
- **Comparing virtual times with `<`.** The counter wraps. Compare the signed difference.
- **Priority inversion** appears as an occasional multi-slice stall of a high-priority thread holding nothing. Look for the lock's owner, not at the waiter.

## Verify

- Two threads fill all general and vector registers with distinct patterns and check them for ten minutes at a 10 kHz tick.
- Ping-pong between two threads through a wait queue a million times on 1, 2 and 4 CPUs. Any hang is a lost wakeup.
- Three CPU-bound threads with weights 1:2:4 receive CPU time in that ratio within a few percent over several seconds.
- Assert at each switch that the incoming thread is not current elsewhere and that the preemption count equals the expected constant.
- Create and exit threads continuously; the frame count stays flat.

## References

- [Linux EEVDF scheduler](https://docs.kernel.org/scheduler/sched-eevdf.html)
- [OSTEP: free operating systems textbook, scheduling chapters](https://pages.cs.wisc.edu/~remzi/OSTEP/)
- [xv6 book, RISC-V edition](https://pdos.csail.mit.edu/6.828/2023/xv6/book-riscv-rev3.pdf)
