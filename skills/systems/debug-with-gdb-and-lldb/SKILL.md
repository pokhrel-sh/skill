---
name: debug-with-gdb-and-lldb
description: Drive gdb or lldb efficiently on live native processes using watchpoints, conditional and counted breakpoints, scripted sessions and thread control, with equivalents for both. Use when printf debugging stalls, a variable changes and nobody knows who wrote it, the bug appears on the millionth iteration, values are optimized out, or attach is not permitted. Not for post-mortem files; see debug-native-crashes-from-core-dumps.
license: MIT
metadata:
  subcategory: debugging
  technologies: c, c++, rust, gdb, lldb
  stage: debug
  level: mid
  environment: any
  tools: gdb, lldb
  outputs: located defect, reusable debugger script
  related: debug-native-crashes-from-core-dumps, record-and-replay-with-rr, find-memory-bugs-with-sanitizers, debug-deadlocks-in-native-code, debug-firmware-with-jtag-swd
  version: '1.0'
  provenance: original
---

# Debug with gdb and lldb

End state: the exact instruction that breaks an invariant is found in a few scripted steps, and the session can be repeated by someone else.

## Command map

| Task | gdb | lldb |
|---|---|---|
| Who writes this address | `watch -l obj->len` | `watchpoint set expression -w write -s 8 -- &obj->len` |
| Conditional break | `break f.c:42 if n > 100` | `br set -f f.c -l 42 -c 'n > 100'` |
| Skip first N hits | `ignore 1 N` | `br modify -i N 1` |
| Break on C++ throw | `catch throw` | `br set -E c++` |
| All stacks | `thread apply all bt` | `bt all` |
| Print without stopping | `dprintf f.c:42,"n=%d\n",n` | `br command add` with `p n` and `continue` |
| Struct layout | `ptype /o struct s` | `type lookup s` (no offsets; use `pahole` for those) |
| Follow the child | `set follow-fork-mode child` | `settings set target.process.follow-fork-mode child` |

## Workflow

1. **Build for debugging without changing the bug**: `-g3 -Og`, or keep `-O2 -g` if the fault needs it. For "optimized out" values go up a frame, look at the register in the disassembly, or recompile just that file at `-O0`.
2. **Memory changed by an unknown writer.** Stop after the object is constructed, then watch its *address*. In gdb plain `watch obj->len` is re-evaluated as an expression and ends when `obj` goes out of scope; `-l` fixes the address. x86 has four debug registers of up to 8 bytes each. Beyond that gdb falls back to single-stepping, which is thousands of times slower and sees only the current thread. Check that it says "Hardware watchpoint".
3. **Failure at the Nth iteration.** Count, then come back to just before it:

   ```text
   (gdb) break process_item
   (gdb) ignore 1 100000000
   (gdb) run                      # crashes
   (gdb) info breakpoints         # "already hit 48213 times"
   (gdb) ignore 1 48212
   (gdb) run                      # stops on the fatal call
   ```

   This needs a deterministic input. If it is not, use a record-and-replay tool.
4. **Isolate a thread**: `set scheduler-locking step` keeps other threads from running while you step. Use `on` only briefly, because calling a function that needs a lock held by a frozen thread hangs.
5. **Save the session** as a script and run it unattended:

   ```bash
   gdb -q -batch -x find.gdb --args ./app input.bin
   lldb -b -s find.lldb -- ./app input.bin
   ```

   In lldb use `-k` for commands to run only if the process crashes.

## Attach problems

- `ptrace: Operation not permitted` on Linux: `kernel.yama.ptrace_scope=1` allows only parents. Start the program from the debugger, use sudo, or call `prctl(PR_SET_PTRACER, ...)` in it. Containers need `--cap-add=SYS_PTRACE`.
- Only one tracer at a time: a running `strace` or another debugger blocks the attach.
- macOS refuses system binaries and those with a hardened runtime that lack the `com.apple.security.get-task-allow` entitlement. Sign development builds with it. gdb is not practical on Apple silicon; use lldb.

## Pitfalls

- A conditional breakpoint stops the process on *every* hit to evaluate the condition. On a hot line compile the test in: `if (cond) __builtin_trap();` or `raise(SIGTRAP)`.
- `print f(x)` runs code in the target and can change its state, deadlock or trigger other breakpoints.
- gdb disables address randomisation, so a layout-dependent bug may vanish. Try `set disable-randomization off`.
- Pending breakpoints with a typo never fire. Check `info breakpoints`, or lldb's "no locations (pending)".
- Inlined functions have several locations or none; break by file and line.
- Stopping longer than a peer's or watchdog's timeout creates new failures. Raise those first.

## Verify

- The watchpoint stops at the same instruction in repeated runs, and correcting that line removes the symptom.
- Rerun the saved script on the fixed build: the breakpoint condition is never met.

## References

- [GDB: setting watchpoints](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Set-Watchpoints.html)
- [GDB to LLDB command map](https://lldb.llvm.org/use/map.html)
- [ptrace_scope (Yama)](https://docs.kernel.org/admin-guide/LSM/Yama.html)
