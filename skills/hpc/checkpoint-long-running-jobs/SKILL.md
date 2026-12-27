---
name: checkpoint-long-running-jobs
description: Add restartable checkpoints to simulations and batch jobs, with an interval derived from failure rate, atomic writes, signal handling and tested restarts. Use when jobs exceed the queue time limit, get preempted or die with nodes, when checkpoints take too much runtime, or when a restarted run diverges from the original. Not for LLM agent state; see checkpoint-long-running-agents.
license: MIT
metadata:
  subcategory: distributed
  technologies: slurm, mpi, hdf5, lustre
  stage: implement
  level: senior
  environment: linux cluster
  tools: sbatch, scontrol
  outputs: checkpoint format, restart path, requeue script, restart test
  related: write-slurm-job-scripts, write-crash-consistent-files, write-mpi-domain-decomposition, checkpoint-long-running-agents
  version: '1.0'
  provenance: original
---

# Checkpoint long-running jobs

End state: any job can be killed at any moment and loses at most one interval, and a restarted run reproduces an uninterrupted one.

## Workflow

1. **List the state.** Fields, time and step number, random generator state, adaptive step size, accumulated statistics, iterative-solver history, open output positions. Leave out what can be recomputed. Forgotten generator state and running averages are the usual reasons why restarts diverge.
2. **Choose the interval from numbers.** A first estimate is `sqrt(2 * C * M)`, with C the time to write one checkpoint and M the mean time between failures *of the job*, which is node MTBF ÷ number of nodes. With nodes failing every 5 years, 1,000 nodes and C = 5 minutes, M is about 44 hours and the interval about 2.7 hours. Add a checkpoint before each planned end.
3. **Write atomically**: into a temporary name, flush and `fsync`, then rename. Keep at least two generations. Move a small `latest` pointer last, only after every rank reports success through a reduction.
4. **Include metadata**: format version, code revision, grid size, rank count, step, checksums. Refuse to load a mismatch with a message that names the field.
5. **Prefer one shared file through parallel HDF5 or MPI-IO**, so a restart can use a different number of ranks. If you write one file per rank for speed, store the decomposition with it.
6. **Handle the deadline** as below.
7. **Restart by default**: the program looks for `latest` at start, so the same script serves the first run and every continuation.

## Stopping before the time limit under Slurm

```bash
#!/bin/bash
#SBATCH --time=24:00:00
#SBATCH --signal=USR1@900
#SBATCH --requeue
#SBATCH --open-mode=append

srun ./solver --resume-latest
rc=$?
if [ "$rc" -eq 85 ]; then
  scontrol requeue "$SLURM_JOB_ID"
fi
exit "$rc"
```

The solver catches SIGUSR1, sets a flag, writes a checkpoint at the next step boundary and exits with a code of your choosing (85 here). Three details decide whether this works:

- Without `B:` the signal goes to the job steps and not to the batch shell, which is what you want here. With `B:`, only the shell gets it, and bash runs a trap only after the foreground command ends, so `srun` would have to run in the background followed by `wait`.
- The signal may arrive up to 60 seconds early. Leave checkpoint time plus one step as margin.
- Reaching the time limit does not requeue a job. `--requeue` covers node failure and preemption only, hence the explicit `scontrol requeue`.

## Pitfalls

- **Doing I/O inside the signal handler** can deadlock. Set a flag only.
- **Ranks seeing the signal at different steps** produce a mixed checkpoint. Agree through an `MPI_Allreduce` on the flag at each step.
- **An endless requeue loop** if the solver crashes right after restart. Compare the step with the previous run, or limit by `SLURM_RESTART_COUNT`.
- **Lustre striping**: a large shared file on a single storage target is slow. Set `lfs setstripe -c` on the directory *before* the file exists.
- **Quota**: generations × size × concurrent jobs. A full disk while writing must leave the older checkpoint intact.

## Verify

- Run 100 steps straight, and 50 + restart + 50. Fields match bit for bit, or differ only by documented reduction rounding.
- Send `SIGKILL` at random times, including during a write, 20 times. Every restart succeeds from some complete generation.
- Truncate the newest file; the program must detect it and fall back.
- Report the checkpoint share of runtime. Well above the estimate means I/O needs work, not a longer interval.

## References

- [sbatch: signal and requeue options](https://slurm.schedmd.com/sbatch.html)
- [Daly: optimum checkpoint interval](https://doi.org/10.1016/j.future.2004.11.016)
- [Configuring Lustre file striping](https://wiki.lustre.org/Configuring_Lustre_File_Striping)
