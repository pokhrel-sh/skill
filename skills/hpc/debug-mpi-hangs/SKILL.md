---
name: debug-mpi-hangs
description: Diagnose MPI jobs that stop making progress by collecting stacks from all ranks, separating deadlock from slowness, and exposing send-buffering bugs. Use when a job hangs at larger message sizes or rank counts, sits in MPI_Wait or MPI_Allreduce forever, stalls after one rank died, or hangs only on another MPI library. Not for local thread deadlocks; see debug-deadlocks-in-native-code.
license: MIT
metadata:
  subcategory: distributed
  technologies: mpi, open mpi, mpich, slurm
  stage: debug
  level: senior
  environment: linux cluster
  tools: gdb, mpirun, srun
  outputs: per-rank stack summary, cause, minimal reproducer, guard in ci
  related: write-mpi-domain-decomposition, overlap-mpi-communication, debug-deadlocks-in-native-code, write-slurm-job-scripts, debug-with-gdb-and-lldb
  version: '1.0'
  provenance: original
---

# Debug MPI hangs

End state: you can say which ranks wait for what, which call never happened, and why.

## Workflow

1. **Is it hung or slow?** Take stacks twice, 30 seconds apart. Ranks at 100% CPU prove nothing, because MPI libraries usually poll while waiting.
2. **Collect every rank's stack**, on processes of your own job:

   ```bash
   srun --jobid="$JOBID" --overlap --ntasks-per-node=1 \
     bash -c 'for p in $(pgrep -u "$USER" -x my_solver); do
       gdb -p "$p" -batch -ex "thread apply all bt" > "stack.$(hostname).$p" 2>&1; done'
   ```

   `--overlap` is needed, or the new step waits for resources the job already holds. If attaching is refused, check `kernel.yama.ptrace_scope`. With Open MPI you can plan ahead: `mpirun --timeout 600 --get-stack-traces ...` prints them at the deadline.
3. **Group identical stacks.** The interesting rank is usually the odd one out, not the 1,023 waiting in the same collective.
4. **Match the picture to a cause:**

   | Picture | Likely cause |
   |---|---|
   | All in `MPI_Send` | Everyone sends first and relies on buffering |
   | Most in a collective, one elsewhere | That rank took another branch, or left a loop early |
   | Ranks in *different* collectives | Order mismatch, often from a rank-dependent `if` |
   | All in `MPI_Wait`, one rank missing | It crashed or exited without `MPI_Abort` |
   | All in `MPI_Recv` | Tag, source or communicator mismatch |
   | Some in `MPI_Finalize` | An unreceived message or an incomplete request |

5. **Confirm with an experiment** (next section), then shrink to the fewest ranks that still hang.

## Expose hidden dependence on buffering

`MPI_Send` may return early for small messages and block until the receive for large ones. The threshold depends on library, transport and settings, so correct-looking code fails when the grid grows. Remove the luck by interposing a synchronous send:

```c
#include <mpi.h>
int MPI_Send(const void *b, int n, MPI_Datatype t, int dst, int tag, MPI_Comm c) {
    return PMPI_Ssend(b, n, t, dst, tag, c);
}
```

Link this file into a debug build and run the normal test suite with small inputs. Each unsafe exchange now hangs immediately. The repair is `MPI_Sendrecv`, or posting `MPI_Irecv` before sending.

## Pitfalls

- **Convergence tests on local values.** Ranks that decide individually to stop leave others in a collective. Reduce the value, then have all ranks test the same number. Floating-point tests on different node types can disagree even for "the same" value, so broadcast the decision.
- **A library sharing your communicator** can steal messages with equal tags. Give it an `MPI_Comm_dup`.
- **Threads.** Compare the `provided` level returned by `MPI_Init_thread` with what you use; a request for `MPI_THREAD_MULTIPLE` may be downgraded without an error.
- **Output buffering hides the last messages.** Print to stderr with the rank, and flush.
- **A dead rank under Slurm** leaves the rest waiting unless the step is started with `srun --kill-on-bad-exit=1`; the site default is often 0.
- **A truly healthy program on a broken fabric.** If the same ranks or hosts are always involved, swap the node before the code.

## Verify

- The minimal reproducer hangs before the fix and finishes after it, over 100 runs.
- The synchronous-send build passes the full suite; keep it as a CI job.
- Run under a second MPI implementation and with an MPI correctness checker such as MUST, which reports deadlocks, type mismatches and leaked requests.
- Every production job has a watchdog: no completed step within a set time triggers a stack dump and an abort.

## References

- [MPI 4.1: semantics of nonblocking communication](https://www.mpi-forum.org/docs/mpi-4.1/mpi41-report/node75.htm)
- [Open MPI: debugging applications](https://docs.open-mpi.org/en/main/app-debug/index.html)
- [mpirun options](https://docs.open-mpi.org/en/main/man-openmpi/man1/mpirun.1.html)
