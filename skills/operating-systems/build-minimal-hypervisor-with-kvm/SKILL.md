---
name: build-minimal-hypervisor-with-kvm
description: Write a small virtual machine monitor on the Linux KVM API that runs guest code, handles port and MMIO exits, and grows to boot a Linux kernel. Use when KVM_RUN returns KVM_EXIT_FAIL_ENTRY, KVM_EXIT_SHUTDOWN or KVM_EXIT_INTERNAL_ERROR, a guest hangs at HLT, or you need a purpose-built sandbox VMM. Not for running an existing VMM; see run-microvms-with-firecracker.
license: MIT
metadata:
  subcategory: virtualization
  technologies: kvm, linux, x86-64, c, rust
  stage: implement
  level: senior
  environment: linux host with /dev/kvm
  tools: trace-cmd, perf kvm, gdb
  outputs: vmm source, guest payloads, exit statistics
  related: run-microvms-with-firecracker, emulate-hardware-with-qemu, build-hobby-kernel-boot-path, implement-page-tables-and-paging, trace-kernel-with-ftrace-and-perf
  version: '1.0'
  provenance: original
---

# Build a minimal hypervisor with KVM

End state: your process creates a VM, runs guest instructions natively, services its device accesses, and explains every exit it does not expect.

## Workflow

1. **Check the interface**: open `/dev/kvm`, require `KVM_GET_API_VERSION == 12`, and query each optional feature with `KVM_CHECK_EXTENSION` on the VM descriptor.
2. **Create in this order**: `KVM_CREATE_VM`, on Intel `KVM_SET_TSS_ADDR`, then `KVM_CREATE_IRQCHIP` if you want in-kernel interrupt controllers, memory slots, and only then `KVM_CREATE_VCPU`. The interrupt chip must precede the vCPUs.
3. **Map the shared run structure** with the size from `KVM_GET_VCPU_MMAP_SIZE`, not `sizeof(struct kvm_run)`; exit data sits beyond it.
4. **Start with a 16-bit payload.** Read the special registers, set `cs.base` and `cs.selector` to 0, set `rip` to the load address and `rflags` to `2`. Bit 1 is architecturally always set, and zero causes an entry failure.
5. **Loop on `KVM_RUN`**. For `KVM_EXIT_IO`, the data is at `(char *)run + run->io.data_offset`, with `count` elements of `size` bytes. A string instruction gives `count > 1`.
6. **Set CPUID** from `KVM_GET_SUPPORTED_CPUID` with `KVM_SET_CPUID2` before entering 64-bit code. A new vCPU has empty CPUID, so guests see no long mode support.
7. **Boot Linux** by the 64-bit boot protocol: a zeroed `boot_params` page with the copied setup header, an e820 map, identity-mapped page tables, `EFER.LME|LMA`, `rsi` at `boot_params`, entry at load address `+ 0x200`.
8. **Add virtio-mmio** with `KVM_IOEVENTFD` for guest kicks and `KVM_IRQFD` for interrupts, which keeps the vCPU thread out of the device path.

## Decisions

| Exit | Interpretation |
|---|---|
| `KVM_EXIT_FAIL_ENTRY` with reason `0x80000021` | Inconsistent guest state on Intel. Dump the special registers; segment attributes are the usual fault |
| `KVM_EXIT_SHUTDOWN` | Guest triple fault. Load an IDT that writes the vector to a debug port |
| `KVM_EXIT_MMIO` at an address you never planned | Hole in the memory slots, or a wild guest pointer |
| `KVM_EXIT_INTERNAL_ERROR` | KVM could not emulate an instruction, commonly code executing from an MMIO area |

## Pitfalls

- **HLT exits to you only without the in-kernel irqchip.** With it, the vCPU sleeps inside the kernel and `KVM_RUN` never returns, which looks like a hang.
- **An I/O exit is unfinished** until you re-enter. The instruction pointer advances on the next `KVM_RUN`, so saving registers right after an exit captures a half-done instruction. Re-enter once with `immediate_exit = 1` first.
- **Stopping a vCPU thread.** A signal that arrives just before `KVM_RUN` is lost. Set `run->immediate_exit` in the signal handler.
- **vCPU ioctls belong to the thread that created the vCPU**; calling from elsewhere works but is slow, and it blocks while the vCPU runs.
- **Guest memory is hostile input.** Another vCPU can alter a descriptor after you check it. Copy it once, validate, and bounds-check the address translation, including wraparound.

## Verify

- The first payload writes a string to port `0x3f8` and halts; your output shows it.
- Run `kvm-unit-tests` flat images that need only a serial port and the debug-exit device.
- `perf kvm stat live` shows the exit reasons. An idle Linux guest should settle to a low rate; thousands per second of one kind identify a polling loop.
- `trace-cmd record -e kvm` shows the last exits before a failure with guest RIP.
- Fuzz device registers from the guest under AddressSanitizer in the VMM.

## References

- [KVM API](https://docs.kernel.org/virt/kvm/api.html)
- [Linux x86 boot protocol](https://docs.kernel.org/arch/x86/boot.html)
- [LWN: Using the KVM API](https://lwn.net/Articles/658511/)
