---
name: emulate-hardware-with-qemu
description: Use QEMU to run and debug firmware, kernels and drivers without the hardware, and write device models for missing peripherals. Use when a target board is unavailable, a driver needs a PCI or MMIO device to talk to, early boot must be single-stepped, or guest behaviour differs between KVM and TCG. Not for writing the monitor itself; see build-minimal-hypervisor-with-kvm.
license: MIT
metadata:
  subcategory: virtualization
  technologies: qemu, c, linux
  stage: test
  level: senior
  environment: linux or macos host
  tools: qemu, gdb, qtest
  outputs: qemu command line, device model, automated boot test
  related: build-minimal-hypervisor-with-kvm, build-hobby-kernel-boot-path, write-linux-character-drivers, build-custom-linux-images-with-yocto-or-buildroot, build-hardware-in-the-loop-rigs
  version: '1.0'
  provenance: original
---

# Emulate hardware with QEMU

End state: a scripted boot of the real software against a virtual board, with the device under development modelled closely enough that driver bugs appear before hardware does.

## Decisions

- **TCG or KVM.** TCG runs any architecture, single-steps reliably and logs with `-d`. KVM needs the same architecture and is fast. TCG is lenient: missing barriers, cache maintenance and alignment faults frequently go unnoticed.
- **Machine**: `virt` for generic Arm and RISC-V work, `q35` for x86 with PCIe, `microvm` for the fastest boot without PCI. Use a real board model only if your firmware touches its peripherals.
- **How to supply a device**: an existing one (`-device help`), the teaching device `edu` (PCI ID `1234:11e8`, with MMIO, an interrupt and DMA), a stub from `create_unimplemented_device()`, or your own model.

## Workflow

1. **Fix a reproducible command** with explicit choices:

   ```bash
   qemu-system-aarch64 -M virt -cpu cortex-a72 -m 1G -nographic -no-reboot \
     -kernel Image -append "console=ttyAMA0 panic=-1" -initrd rootfs.cpio.gz \
     -d guest_errors,unimp -D qemu.log
   ```

   `guest_errors` and `unimp` report accesses to missing registers, which is the best list of what your model still lacks.
2. **Debug early boot** with `-s -S`, then in GDB `target remote :1234`. Use `hbreak` before the MMU is on, since software breakpoints write to an address that may not be mapped yet.
3. **Write the model** as a QOM type: state struct, `MemoryRegionOps`, `realize`, reset, and a `VMStateDescription`. Set `.valid` to the access sizes the hardware accepts and `.impl` to what your code handles; QEMU splits or widens between them.
4. **Model the failure behaviour**: busy bits that stay set for a while, FIFO overruns, interrupts that remain asserted until acknowledged. Drive delays with a `QEMU_CLOCK_VIRTUAL` timer. An instantly successful device hides every polling bug.
5. **Do DMA through the device's address space** (`pci_dma_read`, `dma_memory_read`), not by casting guest addresses, so that an IOMMU is honoured.
6. **Test without a guest** using qtest: write registers, step the clock, check the interrupt line.
7. **Automate**: feed the serial console to a script with a timeout, and return the result through a guest shutdown with a status.

## Pitfalls

- **Single-stepping never leaves the timer interrupt.** QEMU masks interrupts and timers during steps by default. Read or change it with `maintenance packet Qqemu.sstep=0x5`.
- **A guest-triggerable `assert` or `abort`** in a model kills the VM and counts as a bug. Log with `qemu_log_mask(LOG_GUEST_ERROR, ...)` instead.
- **Level interrupts pulsed like edges** get lost. Keep the line high while the status register shows a pending bit.
- **Machine types without a version** (`q35`, `virt`) change with each release. Pin `pc-q35-X.Y` for saved states and stable tests.
- **Timing measured under TCG means nothing.** `-icount shift=auto` makes it repeatable, not realistic.
- **Internal APIs move**: `class_init` now takes `const void *data`, and older tutorials do not compile.

## Verify

- The same kernel and driver binary runs unmodified on the model and, later, on the board. List each difference in the driver as a model bug or a hardware erratum.
- Record a failing run with `-icount shift=auto,rr=record,rrfile=run.bin` and replay it; the failure reproduces identically.
- Unload, reload and reset the driver a hundred times, and compare registers with the reset values in the data sheet.
- Run the driver with KVM on a host of the same architecture, when one is available, to expose missing barriers.

## References

- [QEMU GDB usage](https://www.qemu.org/docs/master/system/gdb.html)
- [QEMU memory API](https://www.qemu.org/docs/master/devel/memory.html)
- [EDU device specification](https://www.qemu.org/docs/master/specs/edu.html)
- [Record/replay](https://www.qemu.org/docs/master/system/replay.html)
