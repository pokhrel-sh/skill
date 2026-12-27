---
name: operate-slurm-clusters
description: Run a Slurm cluster day to day, covering drained nodes, scheduler tuning, resource limits, accounting and safe upgrades. Use when nodes stay down or drain with "Kill task failed", the queue is stuck while nodes are idle, users bypass memory limits, slurmctld is sluggish, or a version upgrade is planned. Not for writing user jobs; see write-slurm-job-scripts.
license: MIT
metadata:
  subcategory: clusters
  technologies: slurm, mariadb, linux
  stage: operate
  level: senior
  environment: linux cluster
  tools: scontrol, sinfo, sdiag, sprio, sacctmgr
  outputs: triage runbook, slurm configuration changes, upgrade plan
  related: write-slurm-job-scripts, containerize-hpc-workloads, checkpoint-long-running-jobs, write-operational-runbooks
  version: '1.0'
  provenance: original
---

# Operate Slurm clusters

End state: every unavailable node has a known reason, idle capacity is explained, limits are enforced by the kernel, and upgrades follow the supported order.

## Workflow

### Triage first

```bash
sinfo -R                          # reason, who and when for down or drained nodes
sinfo -N -o "%N %T %C %m"         # state, CPUs allocated/idle/other/total, memory
scontrol show node "$NODE"
squeue --start --state=PENDING    # expected start times
sprio -l                          # why one job outranks another
sdiag                             # scheduler cycle times, backfill depth, RPC load
```

| Symptom | Look at |
|---|---|
| `Kill task failed` drain | A process stuck in uninterruptible I/O, usually a shared filesystem. Fix the mount, then resume |
| Node down after a reboot | `ReturnToService=0` (the default) keeps it down until an administrator acts |
| Node drains itself with low memory or CPU counts | Real hardware no longer matches the node line; compare with `slurmd -C` |
| Idle nodes, jobs waiting | Limits (`AssocGrp`, `QOSMax`), a reservation, a large job holding nodes, or backfill not looking far enough |
| Commands time out | `sdiag` RPC counts by user; often a script calling `squeue` in a loop |

Drain with a reason, always: `scontrol update nodename=NODE state=drain reason="disk errors, ticket 123"`. Running jobs finish. Setting `down` kills them.

### Then check these settings

- **Backfill horizon.** `bf_window` defaults to 1,440 minutes. If your longest partition allows 7 days, set it to at least that, or large jobs can starve; raise `bf_resolution` along with it. `bf_max_job_test` defaults to 500, so with thousands pending the rest are never considered in a cycle. Limit each user with `bf_max_job_user` in the same change.
- **Memory enforcement.** It needs memory as a consumable resource (a `CR_*_Memory` value in `SelectTypeParameters`; confirm with `scontrol show config`), `TaskPlugin=task/cgroup`, and `ConstrainRAMSpace=yes` in `cgroup.conf`. Without all three, one job can take down a shared node.
- **Device isolation.** `ConstrainDevices=yes`, or users reach GPUs that belong to other jobs simply by resetting an environment variable.
- **Process tracking.** `ProctrackType=proctrack/cgroup`; the alternatives miss processes that detach.
- **Health check.** `HealthCheckInterval` is 0 by default, meaning the configured program never runs.

### Upgrade in this order

1. Read the release notes for every version you pass. From 24.11 on, a release accepts the three previous major releases; older ones only two. A larger jump needs an intermediate stop, or running jobs and state are lost.
2. Back up `StateSaveLocation`, the configuration directory and the accounting database.
3. **Order: `slurmdbd`, then `slurmctld`, then `slurmd`, then the clients.**
4. Start the new `slurmdbd` in the foreground as the Slurm user for the first run. Converting the tables can take tens of minutes, and a systemd start timeout may kill it midway.
5. Raise `SlurmdTimeout` and `SlurmctldTimeout` beforehand, so slow restarts do not mark nodes down.
6. Rebuild custom plugins and any MPI linked against Slurm's libraries.

## Rollback

Downgrading is unsupported once a new daemon has started, because it rewrites its state. Going back means restoring all three backups and losing everything since. Practise on a test cluster with a copy of the production database, and note how long the conversion takes.

## Pitfalls

- **Different `slurm.conf` files across nodes** cause strange partial failures. Use configless mode or configuration management, and compare hashes.
- **Purging accounting data** is irreversible, and the first purge on an old database can lock it for a long time. Archive first, and purge in steps.
- **Letting distribution repositories update Slurm.** EPEL carries packages; exclude `slurm*` there.

## Verify

- Submit a canary job per partition every few minutes and alert on time to start and failure.
- Run a job that allocates twice its memory request; it must be killed, and only it.
- From a one-GPU job on a shared node, `nvidia-smi -L` lists one device.
- After tuning, compare utilisation and median wait over two comparable weeks, not one afternoon.

## References

- [slurm.conf](https://slurm.schedmd.com/slurm.conf.html)
- [Slurm upgrade guide](https://slurm.schedmd.com/upgrades.html)
- [cgroup.conf](https://slurm.schedmd.com/cgroup.conf.html)
- [Scheduling configuration guide](https://slurm.schedmd.com/sched_config.html)
