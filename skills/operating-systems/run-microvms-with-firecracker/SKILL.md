---
name: run-microvms-with-firecracker
description: Run and operate Firecracker microVMs with the jailer, tap networking, rate limits and snapshots, safely across many tenants. Use when executing untrusted code with VM isolation, when a guest fails to boot or has no network, when restored snapshots share random numbers or IP addresses, or when boot time matters. Not for namespace-only sandboxes; see isolate-processes-with-namespaces-and-cgroups.
license: MIT
metadata:
  subcategory: virtualization
  technologies: firecracker, kvm, linux
  stage: operate
  level: senior
  environment: linux host with /dev/kvm
  tools: firecracker, jailer, curl, nft
  outputs: vm launch script, jailer configuration, snapshot workflow, density limits
  related: build-minimal-hypervisor-with-kvm, isolate-processes-with-namespaces-and-cgroups, design-security-boundaries-and-sandboxing, harden-linux-servers, emulate-hardware-with-qemu
  version: '1.0'
  provenance: original
---

# Run microVMs with Firecracker

End state: each workload runs in its own jailed microVM with bounded CPU, memory, disk and network, and restored clones do not share identity.

Behaviour below refers to Firecracker 1.16 to 1.19. Check with `firecracker --version`.

## Discover

- `/dev/kvm` must be accessible. Most cloud VMs need nested virtualisation or a bare-metal instance.
- Host kernels validated upstream: 5.10, 6.1 and 6.18. Other versions may work but are not in the test matrix.
- Guest kernel: an uncompressed `vmlinux` on x86-64, `Image` on arm64, with virtio-mmio, or virtio-pci if you start with `--enable-pci`. A distribution `bzImage` does not load.

## Workflow

1. **Boot one by hand** through the API socket: `PUT /boot-source`, `PUT /drives/rootfs`, `PUT /machine-config`, `PUT /network-interfaces/eth0`, then `PUT /actions` with `InstanceStart`. Use `console=ttyS0 reboot=k panic=1` as boot arguments while debugging.
2. **Network**: one tap per VM with a `/30`, NAT on the host, and a firewall rule that denies guests the host, other guests and the cloud metadata address.
3. **Move under the jailer.** It chroots to `CHROOT_BASE/firecracker/ID/root`, drops to a unique uid and gid, and applies cgroups. Hard-link or bind the kernel and disks into that directory, and give API paths relative to it.

   ```bash
   jailer --id "$VM_ID" --exec-file /usr/local/bin/firecracker --uid "$VM_UID" --gid "$VM_GID" \
     --cgroup-version 2 --cgroup memory.max=600M --cgroup cpu.max="100000 100000" \
     --netns "/var/run/netns/$VM_ID" --new-pid-ns --daemonize
   ```

4. **Set rate limiters** on each drive and network interface, and disable the serial console in production with `8250.nr_uarts=0`. Guest output is otherwise an unbounded write to the host.
5. **Snapshot for fast starts**: boot, warm up the runtime, `PATCH /vm` to `Paused`, `PUT /snapshot/create`, then load it in fresh processes before any other configuration.

## Pitfalls

- **`--cgroup-version` defaults to 1.** On a host that has only cgroup v2, omitting it makes the jailer look for v1 controllers that are not there.
- **Clones share entropy, UUIDs, tokens and TCP state.** Upstream calls resuming the same state more than once insecure without a uniqueness mechanism. Use a guest kernel with VMGenID support to reseed the kernel generator, and re-create user-space secrets and PRNGs after resume.
- **Clones share an IP and MAC.** Give each its own network namespace with identical inner addressing and NAT outside.
- **The wall clock resumes in the past.** TLS validation fails first. Step the clock in the guest after a restore.
- **The memory file must not change or vanish** while a clone runs; pages load from it on demand. For the same reason the first requests are slow until the working set is read.
- **Diff snapshots without `track_dirty_pages`** rely on `mincore`, and are wrong if the host swaps.
- **Snapshots are tied to the CPU model** and are best restored on the same host kernel version. Use CPU templates for mixed fleets.
- **Restoring on cgroup v1** has high latency; use v2.

## Verify

- From a guest, attempt the metadata address, the host's SSH port and a neighbour's IP. All fail.
- Run a fork bomb, a disk filler and a packet flood in one VM, and measure p99 latency in its neighbour.
- Restore two clones and compare `/proc/sys/kernel/random/uuid` output, application session tokens and MAC addresses as seen by the network.
- Kill the VMM with SIGKILL: tap, namespace, cgroup and chroot directory are reclaimed by your supervisor.
- Record boot-to-ready time as a histogram, separately for cold boot and restore.

## References

- [Production host setup](https://github.com/firecracker-microvm/firecracker/blob/main/docs/prod-host-setup.md)
- [Snapshot support](https://github.com/firecracker-microvm/firecracker/blob/main/docs/snapshotting/snapshot-support.md)
- [Jailer](https://github.com/firecracker-microvm/firecracker/blob/main/docs/jailer.md)
- [Kernel support policy](https://github.com/firecracker-microvm/firecracker/blob/main/docs/kernel-policy.md)
