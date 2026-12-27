---
name: isolate-processes-with-namespaces-and-cgroups
description: Isolate and limit processes directly with Linux namespaces, cgroup v2 and pivot_root, without a container engine. Use when building a job runner or build sandbox, when unshare fails with "Operation not permitted", cgroup writes return EBUSY, or a sandbox leaks mounts and zombies. Not for tightening Docker or Kubernetes; see harden-container-runtime.
license: MIT
metadata:
  subcategory: linux
  technologies: linux, cgroups, namespaces, systemd
  stage: implement
  level: senior
  environment: linux
  tools: unshare, nsenter, systemd-run, lsns, newuidmap
  outputs: sandbox launcher, resource limits, isolation tests
  related: configure-seccomp-and-landlock, harden-container-runtime, understand-linux-oom-killer, run-microvms-with-firecracker, spawn-and-supervise-child-processes
  version: '1.0'
  provenance: original
---

# Isolate processes with namespaces and cgroups

End state: a launcher that starts a command with its own filesystem, process tree, network and hard resource limits, and removes every trace when it ends.

## Decisions

- **Use `systemd-run` or bubblewrap before writing your own.** `systemd-run --scope -p MemoryMax=2G -p TasksMax=256` covers limits; `bwrap` covers unprivileged filesystems. Write a launcher only for integration they cannot offer.
- **Namespaces are not a strong boundary for hostile code.** The kernel is shared. Add a syscall filter, or use a microVM where one kernel bug must not reach other tenants.
- **User namespaces**: they allow root-like setup without privileges, and also expose more kernel code to the unprivileged. Create one, finish the setup, then drop all capabilities.

## Workflow

1. **Create the cgroup before the process.** Enable controllers in the *parent's* `cgroup.subtree_control`, then write limits. Start the child inside it with `clone3(CLONE_INTO_CGROUP)` (5.7+), so that nothing is allocated before the limits apply.
2. **Set at least** `memory.max`, `memory.swap.max`, `pids.max` and `cpu.max` (`"200000 100000"` is two CPUs). Set `memory.oom.group` to 1 so that a job dies as a unit.
3. **Unshare** user, mount, PID, network, IPC, UTS and cgroup namespaces. For the user namespace, write `deny` to `/proc/PID/setgroups` *before* `gid_map`, or the unprivileged write is refused.
4. **Fix mount propagation first**: `mount --make-rprivate /`. systemd makes `/` shared, so without this your mounts appear on the host.
5. **Switch root with `pivot_root`, not `chroot`.** The new root must be a mount point, so bind-mount it on itself, pivot, then `umount -l` the old root.
6. **Mount a fresh `/proc`** after entering the PID namespace. The old one shows host processes, and `ps` output looks right only by accident.
7. **Run a small init as PID 1** that reaps children and forwards signals.
8. **Destroy** by writing 1 to `cgroup.kill` (5.14+), waiting for `populated 0` in `cgroup.events`, then removing the directory.

## Pitfalls

- **`unshare --pid` affects children, not the caller.** Without `--fork`, the first child is PID 1, and after it exits each new fork fails with `Cannot allocate memory`.
- **EBUSY on `cgroup.subtree_control`**: a v2 cgroup cannot both hold processes and enable domain controllers for its children. Move processes to a leaf.
- **`uid_map: Operation not permitted` on Ubuntu 24.04** comes from AppArmor's restriction on unprivileged user namespaces, not from your code. Ship an AppArmor profile for the launcher instead of turning off `kernel.apparmor_restrict_unprivileged_userns` for the host.
- **PID 1 ignores signals it has no handler for.** SIGTERM from inside the namespace does nothing, which looks like a hung job.
- **Programs still see all host CPUs and memory** through `/proc` and `sysconf`, so runtimes oversize thread pools and heaps. Pass explicit limits.
- **Writing to a cgroup owned by systemd** without `Delegate=yes` gets reverted or fights with it.

## Verify

- `lsns -p PID` lists a different inode for each namespace than the host shell's.
- A fork bomb, `tail /dev/zero` and `dd` to the sandbox root each hit a limit, and the host stays responsive. `memory.events` and `pids.events` count the hits.
- Inside, `cat /proc/1/root/etc/hostname`, `ls /sys/fs/cgroup` and `ip link` reveal nothing from the host.
- Kill the launcher with SIGKILL during a job: no process, mount or cgroup is left behind.

## References

- [cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html)
- [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html)
- [user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html)
- [pivot_root(2)](https://man7.org/linux/man-pages/man2/pivot_root.2.html)
