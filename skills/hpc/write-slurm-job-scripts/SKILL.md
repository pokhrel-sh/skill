---
name: write-slurm-job-scripts
description: 'Write sbatch scripts that request the right resources, bind CPUs and GPUs correctly, scale out with arrays and stay debuggable. Use when a job pends forever, is killed as OUT_OF_MEMORY, uses one core out of many, ignores #SBATCH lines, or when hundreds of similar runs must be submitted. Not for administering the scheduler; see operate-slurm-clusters.'
license: MIT
metadata:
  subcategory: clusters
  technologies: slurm, bash
  stage: implement
  level: mid
  environment: linux cluster
  tools: sbatch, srun, sacct, squeue
  outputs: job script, array layout, resource usage report
  related: operate-slurm-clusters, checkpoint-long-running-jobs, containerize-hpc-workloads, debug-mpi-hangs, measure-parallel-scaling
  version: '1.0'
  provenance: original
---

# Write Slurm job scripts

End state: a script that requests what the job uses, fails loudly, records its environment, and can be rerun for one failed input.

## Workflow

### Start from a template (hybrid MPI and OpenMP)

```bash
#!/bin/bash
#SBATCH --job-name=solver
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=4
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x-%j.out

module purge
module load "$TOOLCHAIN"
set -euo pipefail

export OMP_NUM_THREADS="$SLURM_CPUS_PER_TASK"
export OMP_PLACES=cores OMP_PROC_BIND=close

scontrol show job "$SLURM_JOB_ID"
srun --cpus-per-task="$SLURM_CPUS_PER_TASK" --cpu-bind=verbose,cores ./solver "$INPUT"
```

### Know the rules behind it

- **Slurm stops reading `#SBATCH` at the first command.** A directive below a `module load` is an ordinary comment. Shell variables are not expanded in directives either; pass such values on the command line.
- **The `logs` directory must exist at submission.** If it does not, the job fails at once with no output to explain it.
- **Pass `--cpus-per-task` to `srun` explicitly.** Slurm 22.05 and 23.02 stopped taking it from the allocation, so each task was bound to one core; the 23.11 documentation lists `SLURM_CPUS_PER_TASK` as an input again. Being explicit is right on all of them.
- **`--mem` is per node, `--mem-per-cpu` is per CPU.** Plain numbers are megabytes. `--mem=0` requests all memory of the node.
- **Give an honest `--time`.** Shorter jobs fit into backfill gaps and start earlier; 30% above the measured runtime is a sensible margin.

### Scale to many inputs

Use an array rather than a submission loop:

```bash
#SBATCH --array=0-499%40
#SBATCH --output=logs/%A_%a.out
mapfile -t files < inputs.txt
srun ./solver "${files[$SLURM_ARRAY_TASK_ID]}"
```

- `%40` limits how many run at the same time. The highest allowed index is `MaxArraySize - 1`, and the default for that setting is 1001.
- Freeze `inputs.txt` before submitting. Tasks read it when they start, perhaps hours later.
- If one input takes under a few minutes, process a block of inputs per task, because scheduling costs more than the work.
- Rerun failures only: `sbatch --array=17,203 job.sh`. Chain stages with `--dependency=afterok:JOBID`, plus `--kill-on-invalid-dep=yes`, or a failed parent can leave the child pending forever.

### Add GPUs

Request with `--gpus-per-task` or `--gpus-per-node`. The first also binds each task to its own device, so every rank sees device 0. If an MPI or collective library must reach neighbouring GPUs directly, use `--gpus-per-node` with `--gpu-bind=none` and select by local rank.

## Pitfalls

- **`set -u` before `module load`** aborts on many sites, because their module scripts read unset variables. Enable it afterwards.
- **Several `srun` steps in the background** wait for each other unless each states its share: `srun --exact -n1 -c4 --mem=8G ... &`, followed by `wait`.
- **Submitting from a loaded environment.** The job inherits your shell's variables by default, so it works for you and fails for a colleague. `--export=NONE` avoids that, but the setting carries over to `srun`; add `export SLURM_EXPORT_ENV=ALL` to the script, or the steps lose the modules you loaded.
- **Pending reason**: `squeue --me -o "%i %T %r"`. `Priority` and `Resources` mean wait. `QOSMax...` and `AssocGrp...` mean a limit, and waiting may never help.

## Verify

- The first lines of output show the binding mask of each task, covering the number of cores you asked for.
- After the run: `sacct -j "$JOBID" --format=JobID,State,ExitCode,Elapsed,TotalCPU,ReqMem,MaxRSS`. Look at the step lines; the job line has no MaxRSS. TotalCPU ÷ (Elapsed × CPUs) under 50% means over-requesting or a binding error.
- MaxRSS is sampled, so a short spike can be killed as `OUT_OF_MEMORY` while the report shows room.
- `sbatch --test-only job.sh` validates the request without submitting.

## References

- [sbatch](https://slurm.schedmd.com/sbatch.html)
- [srun](https://slurm.schedmd.com/srun.html)
- [Slurm job arrays](https://slurm.schedmd.com/job_array.html)
