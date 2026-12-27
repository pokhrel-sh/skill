---
name: overlap-mpi-communication
description: Hide MPI communication behind computation with nonblocking calls, interior and boundary splitting, and verified background progress. Use when halo exchange or collectives dominate strong scaling, when switching to MPI_Isend brought no speedup, or when all the time moved into MPI_Waitall. Not for building the exchange itself; see write-mpi-domain-decomposition.
license: MIT
metadata:
  subcategory: distributed
  technologies: mpi, open mpi, mpich, ucx
  stage: optimize
  level: senior
  environment: linux cluster
  tools: osu micro-benchmarks, mpi profiler
  outputs: overlap measurement, restructured time step, before and after timings
  related: write-mpi-domain-decomposition, debug-mpi-hangs, measure-parallel-scaling, parallelize-loops-with-openmp
  version: '1.0'
  provenance: original
---

# Overlap MPI communication

End state: time in the final wait drops towards zero because messages really moved during the computation, shown by measurement.

## Baseline

Per rank and step, record: time to post, interior compute, wait, boundary compute. Then time the exchange alone, with no work in between. The best possible saving is `min(exchange, interior compute)`. If waits come from ranks arriving late, you have a load imbalance, and overlap will not repair it; insert a temporary barrier before the exchange to tell the two apart.

## Why nonblocking is not asynchronous

The standard permits a library to move data only while your process is inside some MPI call. Small messages are typically sent eagerly and overlap well. Large ones use a handshake, and if nobody calls MPI, the transfer starts in `MPI_Waitall`. That is the "no speedup" case.

Measure your own stack first: the OSU nonblocking collective benchmarks (`osu_ialltoall`, `osu_iallreduce`) report overlap as a percentage by message size. Write an equivalent for your neighbour pattern in fifty lines.

## Workflow

1. **Post receives first**, then pack and send, then compute the interior, wait, and compute the boundary. Early receives avoid copies through the unexpected-message queue.
2. **Get progress**, trying in this order:

   | Method | Cost |
   |---|---|
   | Transport with hardware-driven large transfers | None; check your fabric and its settings |
   | `MPI_Testall` between tiles of interior work | Code clutter; the interval needs tuning |
   | A dedicated thread that calls MPI | One core per rank, and thread support |
   | Library progress thread (`MPIR_CVAR_ASYNC_PROGRESS=1` in MPICH) | Raises thread level to `MPI_THREAD_MULTIPLE`; may slow small messages |

3. **Tune the test interval** by sweeping the tile size. Start with a poll for each few hundred microseconds of work.
4. **Use persistent requests** (`MPI_Send_init`, `MPI_Startall`) for a fixed pattern. Setup is paid once.
5. **Reconsider the algorithm before the last 10%.** Two halo layers exchanged every second step halve the messages for some redundant work. In Krylov solvers, a pipelined variant hides the reduction behind the matrix product.

## Pitfalls

- **Touching a send buffer before completion** is an error even when the data "has surely left"; a receive buffer may not even be read. This corrupts results rarely and unreproducibly.
- **Splitting costs cache efficiency.** Boundary loops over thin slabs are slow in the non-contiguous direction. If boundary compute grows more than the wait shrinks, the change is a loss.
- **Too small an interior.** Under strong scaling the interior vanishes just when communication matters most; note the rank count where it falls below the exchange time.
- **Derived datatypes may be packed on the CPU at an unexpected moment**, so posting looks expensive. Compare with manual packing by threads.
- **GPU buffers**: a kernel still writing the halo while MPI reads it is a race. Synchronise the packing kernel before `MPI_Isend`.
- **A progress thread placed on a compute core** slows everything. Reserve a core and check the binding.

## Verify

- Wait time per step fell and total step time fell by a similar amount. If the time only moved from the wait into interior compute, polling or memory contention ate the gain.
- Achieved overlap = 1 - (wait after ÷ exchange alone). Report it for each message size in use.
- Results are identical to the blocking version, bit for bit on a reduction-free case.
- Repeat at the largest production scale, since protocol thresholds shift with message size as ranks increase.

## References

- [MPI 4.1: progress](https://www.mpi-forum.org/docs/mpi-4.1/mpi41-report/node48.htm)
- [Open MPI: MPI_Init_thread](https://docs.open-mpi.org/en/main/man-openmpi/man3/MPI_Init_thread.3.html)
- [OSU micro-benchmarks](https://mvapich.cse.ohio-state.edu/benchmarks/)
